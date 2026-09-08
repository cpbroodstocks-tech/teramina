"""Explicit selectors for farm-scoped and cycle-scoped cost documents."""

from teramina.cost_data.models.cost_data_model import CostData


def get_cycle_cost_data(cycle_id: str, model=None):
    """Return cycle costs, falling back to the legacy overloaded farm field."""
    model = model or CostData
    return (
        model.objects(cycle_id=cycle_id).first()
        or model.objects(farm_id=cycle_id).first()
    )


def delete_cycle_cost_data(cycle_id: str):
    """Delete both explicit and legacy cycle-scoped cost documents."""
    CostData.objects(cycle_id=cycle_id).delete()
    CostData.objects(farm_id=cycle_id).delete()
