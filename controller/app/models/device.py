from pydantic import BaseModel

class DeviceCreate(BaseModel):
    device_id: str
    device_name: str
    management_ip: str
    mac_address: str
    ssid: str
    vlan_id: int
    location: str
    device_type: str

class DeviceConfigUpdate(BaseModel):
    device_id: str
    device_name: str
    mac_address: str
    ssid: str
    vlan_id: int
    location: str
    device_type: str