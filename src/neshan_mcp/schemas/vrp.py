"""Input schemas for the VRP (Vehicle Routing Problem) logistic domain."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from neshan_mcp.schemas.common import Latitude, Longitude


class _ApiModel(BaseModel):
    """Snake_case in Python, camelCase on the wire (Neshan's VRP field names)."""

    model_config = ConfigDict(
        alias_generator=to_camel,
        validate_by_name=True,
        validate_by_alias=True,
        serialize_by_alias=True,
    )


class VRPTimeWindow(_ApiModel):
    from_time: str = Field(alias="from", description="Start time, e.g. '06:00:00'.")
    to: str = Field(description="End time, e.g. '18:00:00'.")


class VRPLocation(_ApiModel):
    latitude: Latitude
    longitude: Longitude


class VRPVehicle(_ApiModel):
    id: int | str = Field(
        description="Unique vehicle identifier; echoed back in the route results."
    )
    capacity: int = Field(ge=0, description="Max total delivery+pickup load the vehicle can carry.")
    skills: list[int] = Field(
        default_factory=list,
        description="Arbitrary skill-tag IDs this vehicle has. A job is only assignable to this "
        "vehicle if all of the job's 'skills' are present here.",
    )
    time_window: VRPTimeWindow = Field(description="When this vehicle is available to operate.")
    start_location: VRPLocation | None = Field(
        default=None,
        description="Where this vehicle starts its route. Defaults to the shared 'depot'.",
    )
    end_location: VRPLocation | None = Field(
        default=None,
        description="Where this vehicle's route must end. Defaults to the shared 'depot'.",
    )


class VRPJob(_ApiModel):
    id: int | str = Field(description="Unique job identifier; echoed back in the route results.")
    location: VRPLocation = Field(description="Where this job must be performed.")
    set_up_time: int = Field(default=0, ge=0, description="Setup time in seconds.")
    service_time: int = Field(default=0, ge=0, description="Service time in seconds.")
    delivery: int = Field(
        default=0,
        ge=0,
        description="Load amount dropped off at this job (same unit as vehicle capacity).",
    )
    pickup: int = Field(
        default=0,
        ge=0,
        description="Load amount picked up at this job (same unit as vehicle capacity).",
    )
    priority: int = Field(
        default=1,
        ge=1,
        description=(
            "Relative scheduling priority versus other jobs when not all can be fit "
            "(see platform.neshan.org docs for the exact ordering convention)."
        ),
    )
    skills: list[int] = Field(
        default_factory=list,
        description="Skill-tag IDs required to perform this job. Must be a subset of the "
        "assigned vehicle's 'skills'.",
    )
    time_windows: list[VRPTimeWindow] = Field(
        default_factory=list,
        description="Allowed time window(s) for performing this job.",
    )


class VRPInput(_ApiModel):
    vehicles: list[VRPVehicle]
    jobs: list[VRPJob]
    depot: VRPLocation
    plan_time: int = Field(
        default=45000,
        ge=1000,
        description="Max planning time in milliseconds.",
    )
    solution_strategy: Literal["BEST_EFFORT", "FAST", "THOROUGH"] = "BEST_EFFORT"
    cost_type: Literal["DISTANCE", "DURATION"] = "DISTANCE"
    exploration_level: Literal["LOW", "MEDIUM", "HIGH"] = "MEDIUM"
    routing_engine: Literal["typical", "car", "motorcycle"] = "typical"
    balance_workload: bool = False
    use_time_balancing: bool = False
    use_traffic_multiplier: bool = False
