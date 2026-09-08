# pylint: disable=R0801, E1137

import math

import numpy as np

from teramina.cost_data.selectors import get_cycle_cost_data
from teramina.formulas.harvest_optimization_formula import Optimization
from teramina.data_generator.forecast.forecast_data_dummy_generator import ForecastData
from teramina.data_generator.helpers.utils import (
    parse_harvest_data_input,
    set_params_config,
)

from ..helpers.constant_column import Column
from ..helpers.constant_value import Constant
from ..helpers.shrimp_price import get_price_array

from ..harvest.models.harvest_record_model import HarvestRecord
from .historical.historical_data_generator import HistoricalDataGenerator


MODEL_VERSION = "harvest-gate0-v1"


def _mongo_safe(value):
    """Convert numpy/pandas containers into MongoEngine-safe values."""
    if isinstance(value, dict):
        return {str(key): _mongo_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_mongo_safe(item) for item in value]
    if isinstance(value, np.ndarray):
        return [_mongo_safe(item) for item in value.tolist()]
    if isinstance(value, np.generic):
        return _mongo_safe(value.item())
    if isinstance(value, float) and math.isnan(value):
        return None
    return value


class OptimalDataGenerator(HistoricalDataGenerator):
    """Optimal Data Generator"""

    def __init__(self, cycle_id) -> None:
        self.cycle_id = cycle_id

        super().__init__(cycle_id)

    def __parse_forecast_data(
        self, historical_partial_doc, optimal_ph, optimal_partial_doc
    ):
        historical_partial_doc = np.array(historical_partial_doc)
        optimal_ph = np.array(optimal_ph)
        optimal_partial_doc = np.array(optimal_partial_doc)

        forecast_index = np.where(~np.isin(optimal_partial_doc, historical_partial_doc))
        forecast_ph = optimal_ph[forecast_index]
        forecast_partial_doc = optimal_partial_doc[forecast_index]

        return {
            "forecast_ph": forecast_ph,
            "forecast_partial_doc": forecast_partial_doc,
        }

    def __get_data(self, historical_df):
        harvest = (
            HarvestRecord.objects(cycle_id=self.cycle_id).only("harvest_data").first()
        )
        if harvest:
            harvest_data = parse_harvest_data_input(harvest.harvest_data)
            ph = harvest_data["partial_harvest"]
            partial_doc = harvest_data["partial_doc"]
        else:
            ph = []
            partial_doc = []

        # generate forecasted data
        forecast_object = ForecastData.get_forecast_df(historical_df)

        # set the parameter for the historical data
        (
            init_data,
            population_config,
            growth_config,
            cost_config,
        ) = set_params_config(
            historical_df,
            ph,
            partial_doc,
            forecast_object["historical_docfinal"],
        )

        # initialize the forecase dataframe
        forecast_df = forecast_object["table"]
        forecast_df["abw"] = np.nan

        # restructuring the growth config
        growth_config["t"] = forecast_object["historical_docfinal"]
        growth_config["t0"] = 0
        growth_config["protein_content"] = init_data["protein_content"]

        price_array = get_price_array(self.cycle_id)
        opt_object = Optimization(
            historical_df=historical_df,
            forecast_df=forecast_df,
            growth_config=growth_config,
            population_config=population_config,
            cost_config=cost_config,
            temperature_fr_array=np.loadtxt(
                Constant.FR_TEMPERATURE_ARRAY_PATH, delimiter=","
            ),
            price_array=price_array,
            required_columns=Column.dependent_columns,
            is_ph_as_biomass=True,
        )

        optimal_ph, optimal_partial_doc = opt_object.get_optimal_harvest()
        cost_doc = get_cycle_cost_data(self.cycle_id)
        provenance = {
            "model_version": MODEL_VERSION,
            "input_snapshot": _mongo_safe(
                {
                    "historical_rows": historical_df.to_dict("records"),
                    "forecast_conditions": forecast_df.to_dict("records"),
                    "growth_config": growth_config,
                    "population_config": population_config,
                    "cost_config": cost_config,
                    "price_table": price_array,
                }
            ),
            "assumptions": {
                "partial_harvest_fraction": Optimization.PARTIAL_HARVEST_FRACTION,
                "decision_interval_days": Optimization.HARVEST_DECISION_INTERVAL_DAYS,
                "search_window_days": Optimization.HARVEST_SEARCH_WINDOW_DAYS,
                "forecast_growth": "fixed_0.15_g_per_day",
                "forecast_environment": "historical_means",
                "forecast_survival": "last_observed_value",
            },
            "source_dates": {
                "historical_data_through": _mongo_safe(
                    historical_df["date"].iloc[-1]
                    if "date" in historical_df.columns
                    else None
                ),
                "cost_last_updated": cost_doc.last_updated if cost_doc else None,
                "price_source_date": None,
            },
        }
        return ph, partial_doc, optimal_ph, optimal_partial_doc, provenance

    def get_optimal_harvest(self, historical_df):
        """Get optimal harvest data"""

        ph, partial_doc, optimal_ph, optimal_partial_doc, provenance = self.__get_data(
            historical_df
        )

        forecast_harvest_info = self.__parse_forecast_data(
            partial_doc, optimal_ph, optimal_partial_doc
        )

        if list(forecast_harvest_info["forecast_partial_doc"]):
            doc_final = forecast_harvest_info["forecast_partial_doc"][-1]
            part_doc_without_final = forecast_harvest_info["forecast_partial_doc"][:-1]
            part_harvest_without_final = forecast_harvest_info["forecast_ph"][:-1]
        else:
            doc_final = Constant.MAX_DOC
            part_doc_without_final = []
            part_harvest_without_final = []

        return {
            "optimal_ph": optimal_ph,
            "optimal_partial_doc": optimal_partial_doc,
            "historical_ph": ph,
            "historical_partial_doc": partial_doc,
            "forecast_ph": forecast_harvest_info["forecast_ph"],
            "forecast_partial_doc": forecast_harvest_info["forecast_partial_doc"],
            "doc_final": doc_final,
            "forecast_partial_doc_without_final_doc": part_doc_without_final,
            "forecast_partial_harvest_without_final_doc": part_harvest_without_final,
            "provenance": provenance,
        }
