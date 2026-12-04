from netbox.plugins import PluginMenuItem

menu_items = (
    PluginMenuItem(
        link="plugins:dcim_assistant:planner",
        link_text="Maintenance assistant",
        permissions=["dcim.view_device", "ipam.view_service"],
    ),
)
