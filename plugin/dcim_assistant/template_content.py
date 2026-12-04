from netbox.plugins import PluginTemplateExtension


class DeviceAssistant(PluginTemplateExtension):
    models = ["dcim.device"]

    def buttons(self):
        if not self.context["request"].user.has_perm("ipam.view_service"):
            return ""
        return self.render("dcim_assistant/button.html")


template_extensions = [DeviceAssistant]
