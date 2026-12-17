from pydantic import BaseModel, Field, IPvAnyAddress


class DeviceOnboardingRequest(BaseModel):
    management_ip: IPvAnyAddress


class DeviceIdentity(BaseModel):
    device_id: str = Field(min_length=1, max_length=50)
    device_name: str = Field(min_length=1, max_length=100)
    mac_address: str = Field(
        pattern=r"^([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}$"
    )
    device_type: str = Field(min_length=1, max_length=50)


class DeviceUpdate(BaseModel):
    device_id: str = Field(min_length=1, max_length=50)
    device_name: str = Field(min_length=1, max_length=100)
    mac_address: str = Field(
        pattern=r"^([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}$"
    )
    ssid: str = Field(min_length=1, max_length=32)
    vlan_id: int = Field(ge=1, le=4094)
    location: str = Field(min_length=1, max_length=100)
    device_type: str = Field(min_length=1, max_length=50)


class DeviceConfigUpdate(BaseModel):
    device_id: str = Field(min_length=1, max_length=50)
    device_name: str = Field(min_length=1, max_length=100)
    mac_address: str = Field(
        pattern=r"^([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}$"
    )
    ssid: str = Field(min_length=1, max_length=32)
    vlan_id: int = Field(ge=1, le=4094)
    location: str = Field(min_length=1, max_length=100)
    device_type: str = Field(min_length=1, max_length=50)
