import copy
from itertools import combinations

import pandas as pd
import numpy as np
from scipy.interpolate import interp1d

# from .weight.weight_kalman import WeightKalman
from .weight.weight_adg import Growth
from .biomass.biomass_formula_based_adg import Biomass

from ..helpers.constant_value import Constant
class Optimization:
    """Optimization service"""

    PARTIAL_HARVEST_FRACTION = 0.25
    HARVEST_DECISION_INTERVAL_DAYS = 7
    HARVEST_SEARCH_WINDOW_DAYS = 60

    def __init__(
        self, historical_df: pd.DataFrame, forecast_df: pd.DataFrame, **kwargs
    ):
        """Optimization service

        Args:
            historical_df (pd.DataFrame): historical farming data
            forecast_df (pd.DataFrame): forecasted farming data
            kwargs: keyword arguments
                growth_config (dict): growth's parameters
                population_config (dict): population's parameters
                cost_config (dict): cost's parameters
                temperature_fr_array (np.ndarray): array of temperature data for FR
                price_array (np.ndarray): array of shrimp price based on the size
                required_columns (list): required columns
                is_ph_as_biomass (bool, optional): ph values condition. Defaults to False.
        """

        # unpack keywords arguments
        growth_config = kwargs.get("growth_config")
        population_config = kwargs.get("population_config")
        cost_config = kwargs.get("cost_config")
        temperature_fr_array = kwargs.get("temperature_fr_array")
        price_array = kwargs.get("price_array")
        required_columns = kwargs.get("required_columns")

        self.historical_population_config = copy.deepcopy(population_config)
        self.price_array = price_array
        self.cost_config = cost_config
        self.historical_population = historical_df["population"].to_numpy()

        # temperature data is list that contains temperature data for fr
        # and the daily temperature data
        self.temperature_data = [
            temperature_fr_array,
            np.append(
                historical_df[required_columns[0]].values,
                forecast_df[required_columns[0]].values,
            ),
        ]

        forecast_population_config = copy.deepcopy(population_config)
        forecast_population_config["initial_stocking"] = historical_df[
            "population"
        ].iloc[-1]
        forecast_population_config["doc_final"] = Constant.MAX_DOC

        forecast_wt, population = self.__generate_forecast_population(
            forecast_df=forecast_df,
            forecast_growth_config=copy.deepcopy(growth_config),
            forecast_population_config=forecast_population_config,
            historical_growth_config=copy.deepcopy(growth_config),
            historical_population_config=copy.deepcopy(population_config),
            required_columns=required_columns,
            forecast_w0=historical_df[required_columns[-1]].iloc[-1],
            # alpha=historical_df[["alpha1", "alpha2", "alpha3", "alpha4"]].iloc[-1],
        )

        self.combined_wt = np.append(
            historical_df[required_columns[-1]].values, forecast_wt
        )
        self.forecast_population = population

    def __generate_forecast_population(self, **kwargs):
        """_summary_

        Args:
            kwargs: Keyword Arguments
                forecast_df (pd.DataFrame):
                forecast_growth_config
                forecast_population_config
                historical_growth_config
                historical_population_config
                required_columns (list):
                forecast_w0 (float):
                alpha (list):
        """
        forecast_df = kwargs.get("forecast_df")
        forecast_growth_config = kwargs.get("forecast_growth_config")
        forecast_population_config = kwargs.get("forecast_population_config")
        historical_growth_config = kwargs.get("historical_growth_config")
        historical_population_config = kwargs.get("historical_population_config")
        required_columns = kwargs.get("required_columns")
        forecast_w0 = kwargs.get("forecast_w0")
        # alpha = kwargs.get("alpha")

        # forecast_growth = WeightKalman(
        #     df=forecast_df,
        #     t=forecast_population_config["doc_final"],
        #     conditions=[
        #         historical_growth_config["temp_condition"],
        #         historical_growth_config["do_condition"],
        #         historical_growth_config["nh3_condition"],
        #     ],
        #     required_columns=required_columns,
        #     t0=historical_population_config["doc_final"],
        #     w0=forecast_w0,
        #     wn=historical_growth_config["wn"],
        # )

        forecast_growth = Growth(
            df=forecast_df,
            t=forecast_population_config["doc_final"],
            conditions=[
                historical_growth_config["temp_condition"],
                historical_growth_config["do_condition"],
                historical_growth_config["nh3_condition"],
            ],
            required_columns=required_columns,
            t0=historical_population_config["doc_final"],
            w0=forecast_w0,
            wn=historical_growth_config["wn"],
        )

        forecast_wt = forecast_growth.wt()
        # forecast_wt = np.zeros(forecast_growth.t - forecast_growth.t0)

        # for idx, day in enumerate(range(forecast_growth.t - forecast_growth.t0)):
        # forecast_wt[idx] = forecast_growth.calculate_weight(
        #     alpha=alpha,
        #     t=day,
        #     t0=day - 1,
        #     w0=forecast_growth.w0 if idx == 0 else forecast_wt[idx - 1],
        #     wn=forecast_growth.wn,
        # )

        forecasting = Biomass(
            t0=historical_population_config["doc_final"],
            t=forecast_population_config["doc_final"],
            population_config=forecast_population_config,
            growth_config=forecast_growth_config,
            df=forecast_df,
            required_columns=required_columns,
            is_docfinal_similar_with_last=False,
            is_forecast=True,
            wt_forecast=forecast_wt,
            is_ph_as_biomass=False,
            use_filtering=True,
        )
        return forecast_wt, forecasting.get_population_values()

    def __set_price_function(self):
        price_data = np.asarray(self.price_array, dtype=float)
        price_data = price_data[np.argsort(price_data[:, 0])]
        return interp1d(
            price_data[:, 0],
            price_data[:, 1],
            bounds_error=False,
            fill_value=0,
        )

    def __generate_candidate_populations(self, t_harvest):
        """Build feasible harvest quantities and post-harvest populations.

        Non-terminal harvests use a fixed, auditable fraction of the living
        population. The final event harvests every remaining animal. Forecast
        survival is applied to the population remaining after each harvest.
        """
        total_combination, total_observation = t_harvest.shape
        if total_observation == 0:
            empty = np.zeros((total_combination, 0), dtype=float)
            return empty, empty.copy()

        matrix_population = np.zeros(
            (total_combination, total_observation), dtype=float
        )
        matrix_harvest = np.zeros_like(matrix_population)
        remaining_population = np.full(
            total_combination, float(self.forecast_population[0])
        )
        future_events = np.flip(
            np.cumsum(np.flip(t_harvest, axis=1), axis=1), axis=1
        )

        for day in range(total_observation):
            if day:
                previous_forecast = self.forecast_population[day - 1]
                survival_ratio = (
                    self.forecast_population[day] / previous_forecast
                    if previous_forecast > 0
                    else 0
                )
                remaining_population *= np.clip(survival_ratio, 0, 1)

            event_today = t_harvest[:, day].astype(bool)
            terminal_event = event_today & (future_events[:, day] == 1)
            partial_event = event_today & ~terminal_event

            harvest_population = np.zeros(total_combination, dtype=float)
            harvest_population[partial_event] = (
                remaining_population[partial_event]
                * self.PARTIAL_HARVEST_FRACTION
            )
            harvest_population[terminal_event] = remaining_population[terminal_event]

            remaining_population -= harvest_population
            matrix_harvest[:, day] = harvest_population
            matrix_population[:, day] = remaining_population

        return matrix_population, matrix_harvest

    def __generate_harvest_schedules(self, total_observation):
        """Return a bounded, deterministic matrix of candidate harvest dates."""
        event_count = max(
            0,
            Constant.MAX_PARTIAL_HARVEST
            - len(self.historical_population_config["ph"]),
        )
        if total_observation <= 0 or event_count == 0:
            return np.zeros((1, max(total_observation, 0)), dtype=int)

        search_start = max(
            0, total_observation - self.HARVEST_SEARCH_WINDOW_DAYS
        )
        candidate_days = list(
            range(
                search_start,
                total_observation,
                self.HARVEST_DECISION_INTERVAL_DAYS,
            )
        )
        if candidate_days[-1] != total_observation - 1:
            candidate_days.append(total_observation - 1)

        if len(candidate_days) < event_count:
            candidate_days = list(range(search_start, total_observation))
        event_count = min(event_count, len(candidate_days))
        schedules = list(combinations(candidate_days, event_count))
        result = np.zeros((len(schedules), total_observation), dtype=int)
        result[np.arange(len(schedules))[:, None], schedules] = 1
        return result

    def generate_required_matrices(self, max_doc=Constant.MAX_DOC):
        """generate required matrices"""
        docfinal = self.historical_population_config["doc_final"]
        total_observation = max_doc - docfinal
        t_harvest = self.__generate_harvest_schedules(total_observation)

        matrix_forecast_population, matrix_forecast_ph = (
            self.__generate_candidate_populations(t_harvest)
        )

        historical_ph = np.zeros(docfinal)
        if self.historical_population_config["partial_doc"]:
            historical_ph[
                np.array(self.historical_population_config["partial_doc"]) - 1
            ] = self.historical_population_config["ph"]

        matrix_population_combined = np.concatenate(
            (
                np.full((t_harvest.shape[0], docfinal), self.historical_population),
                matrix_forecast_population,
            ),
            axis=1,
        )

        matrix_ph = np.concatenate(
            (
                np.full((t_harvest.shape[0], docfinal), historical_ph),
                matrix_forecast_ph,
            ),
            axis=1,
        )
        matrix_wt = np.tile(
            self.combined_wt[: docfinal + total_observation],
            (t_harvest.shape[0], 1),
        )

        # get matrix biomass
        matrix_biomass = (matrix_wt * matrix_population_combined) / 1000

        # get matrix harvested biomass
        matrix_harvested_biomass = (matrix_ph * matrix_wt) / 1000

        return (
            matrix_wt,
            matrix_population_combined,
            matrix_biomass,
            matrix_harvested_biomass,
            matrix_ph,
            total_observation,
            t_harvest.shape[0],  # total of combination data
        )

    def generate_revenue(self, matrix_wt, matrix_harvested_biomass):
        """generate revenue

        Args:
            matrix_wt (np.ndarray): array of weight values
            matrix_harvested_biomass (np.ndarray): array of harvested biomass
        """
        f_price = self.__set_price_function()

        #  size
        matrix_size = 1000 / matrix_wt

        # get matrix price
        matrix_price = np.maximum(f_price(matrix_size), 0)

        # revenue
        matrix_revenue = matrix_harvested_biomass * matrix_price
        return matrix_revenue

    def __get_temp_extrapolation_func(self):
        """generate extrapolation function for temperature data"""
        data = self.temperature_data[0]
        f_15_19 = interp1d(data[:, 0], data[:, 1], fill_value="extrapolate")
        f_19_21 = interp1d(data[:, 0], data[:, 2], fill_value="extrapolate")
        f_21_24 = interp1d(data[:, 0], data[:, 3], fill_value="extrapolate")
        f_24_28 = interp1d(data[:, 0], data[:, 4], fill_value="extrapolate")
        f_28_32 = interp1d(data[:, 0], data[:, 5], fill_value="extrapolate")
        f_33 = interp1d(data[:, 0], data[:, 6], fill_value="extrapolate")
        f_34 = interp1d(data[:, 0], data[:, 7], fill_value="extrapolate")

        return f_15_19, f_19_21, f_21_24, f_24_28, f_28_32, f_33, f_34

    def __adjusted_fr_by_temp(self, f, blind_fr, abw, temperature):
        ranges = [(15, 19), (19, 21), (21, 24), (24, 28), (28, 32), (32, 33), (33, 34)]
        for i, func in enumerate(f):
            condition = (temperature >= ranges[i][0]) & (temperature < ranges[i][1])
            blind_fr[condition] = func(abw[condition])
        return blind_fr / 100

    def __generate_fr(self, total_observation, total_combination, matrix_wt):
        """

        Returns:
            tuple: tuple of
                matrix fr based on temperature
                matrix of doc's value
        """
        docfinal = self.historical_population_config["doc_final"]
        length_cycle = docfinal + total_observation

        # get doc
        doc = np.arange(length_cycle) + 1
        matrix_doc = np.full((total_combination, length_cycle), doc)

        # get temp fr
        f = self.__get_temp_extrapolation_func()
        temp_array = self.__adjusted_fr_by_temp(
            f,
            np.zeros(self.temperature_data[1].shape),
            matrix_wt[0],
            self.temperature_data[1],
        )

        matrix_temp_fr = np.full((total_combination, length_cycle), temp_array)
        return matrix_temp_fr, matrix_doc

    def generate_cost(
        self,
        matrix_temp_fr: np.ndarray,
        matrix_harvested_biomass: np.ndarray,
        matrix_biomass: np.ndarray,
        **kwargs
    ):
        """generate daily cost data

        Args:
            matrix_temp_fr (np.ndarray): matrix fr based on temperature
            matrix_harvested_biomass (np.ndarray): matrix of harvested biomass
            matrix_biomass (np.ndarray): matrix of biomass
            kwargs : keyword arguments
                total_observation (int):
                total_combination (int):
                observed_data (int):

        Returns:
            np.ndarray: matrix of daily cost data
        """

        total_combination = kwargs.get("total_combination")
        length_cycle = self.historical_population_config["doc_final"] + kwargs.get(
            "total_observation"
        )

        # total energy cost
        activity = (matrix_biomass > 0) | (matrix_harvested_biomass > 0)
        matrix_energy = np.tile(
            np.ones(length_cycle) * np.mean(self.cost_config["energy_cost"]) * 820 * 24,
            (total_combination, 1),
        ) * activity

        # total probiotics cost
        matrix_probiotics = np.tile(
            np.ones(length_cycle) * np.mean(self.cost_config["probiotics_cost"]),
            (total_combination, 1),
        ) * activity

        # total labor cost
        matrix_labor = np.tile(
            np.ones(length_cycle) * np.mean(self.cost_config["labor_cost"]),
            (total_combination, 1),
        ) * activity

        # total bonus
        matrix_bonus = matrix_harvested_biomass * np.mean(self.cost_config["bonus"])

        # total harvest
        matrix_harvest_cost = matrix_harvested_biomass * np.mean(
            self.cost_config["harvest_cost"]
        )

        # total feed cost
        matrix_feed_cost = (
            matrix_temp_fr * matrix_biomass * np.mean(self.cost_config["feed_cost"])
        )

        # total other cost
        matrix_other = np.tile(
            np.ones(length_cycle) * np.mean(self.cost_config["other"]),
            (total_combination, 1),
        ) * activity

        # total daily cost
        matrix_day_cost = (
            matrix_energy
            + matrix_probiotics
            + matrix_labor
            + matrix_bonus
            + matrix_harvest_cost
            + matrix_feed_cost
            + matrix_other
        )

        return matrix_day_cost

    def get_optimal_harvest(self):
        """generate optimal harvest values

        Return
            tuple : tuple of list amount of partial harvest and the related DOC
        """
        (
            matrix_wt,
            _,
            matrix_biomass,
            matrix_harvested_biomass,
            matrix_ph,
            total_observation,
            total_combination,
        ) = self.generate_required_matrices()

        matrix_revenue = self.generate_revenue(matrix_wt, matrix_harvested_biomass)
        matrix_temp_fr, matrix_doc = self.__generate_fr(
            total_observation, total_combination, matrix_wt
        )
        daily_cost = self.generate_cost(
            matrix_temp_fr,
            matrix_harvested_biomass,
            matrix_biomass,
            total_observation=total_observation,
            total_combination=total_combination,
        )

        # Get index of max profit
        max_index = np.argmax(np.sum(matrix_revenue - daily_cost, axis=1))

        # Persist and expose harvest quantities in the platform's canonical kg unit.
        selected_ph = matrix_ph[max_index]
        selected_harvested_biomass = matrix_harvested_biomass[max_index]
        selected = selected_ph != 0

        return selected_harvested_biomass[selected], matrix_doc[max_index, selected]
