from netbox.plugins import PluginConfig


class AssistantConfig(PluginConfig):
    name = "dcim_assistant"
    verbose_name = "DCIM Assistant"
    description = "Tra cứu và so sánh phương án bảo trì trên dữ liệu NetBox"
    version = "0.2.0"
    base_url = "dcim-assistant"
    min_version = "4.4.0"
    max_version = "4.4.99"
    default_settings = {"max_age_days": 7}


config = AssistantConfig
