from netbox.plugins import PluginMenuItem

menu_items = (
    PluginMenuItem(
        link="plugins:dcim_assistant:planner",
        link_text="Trợ lý bảo trì",
        permissions=["dcim.view_device", "ipam.view_service"],
    ),
)
