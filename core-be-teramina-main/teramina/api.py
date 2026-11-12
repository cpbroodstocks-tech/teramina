from ninja import NinjaAPI

from teramina.user.controllers.registration_controller import (
    router as registration_router,
)
from teramina.user.controllers.profile_controller import router as profile_router
from teramina.authentication.controllers.authentication_controller import (
    router as authentication_router,
)

from teramina.farm.controllers.farm_controller import router as farm_router
from teramina.pond.controllers.pond_controller import router as pond_router
from teramina.cycle.controllers.cycle_controller import router as cycle_router
from teramina.cycle_data.controllers.cycle_data_controller import (
    router as cycle_data_router,
)

from teramina.research.controllers import router as research_router
from teramina.decision_twin.controllers import router as decision_twin_router

api = NinjaAPI(
    title="Teramina Research API",
    version="v2.0.0",
    description="Method-leader research platform: farms, ponds, cycles, provenance-preserving observations, versioned experiments and gated agent improvement.",
)

api.add_router("/user", registration_router)
api.add_router("/user", authentication_router)
api.add_router("/user", profile_router)

api.add_router("/farm", farm_router)
api.add_router("/pond", pond_router)
api.add_router("/cycle", cycle_router)
api.add_router("/cycle-data", cycle_data_router)

api.add_router("/research", research_router)
api.add_router("/decision-twin", decision_twin_router)
