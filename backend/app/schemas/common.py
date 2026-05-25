from pydantic import BaseModel, ConfigDict


class RichmanBaseModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)
