from django.apps import AppConfig


class WebsiteConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.website"
    verbose_name = "Website Settings"

    def ready(self):
        from django.db.models.signals import post_delete, post_save

        from .services import invalidate_public_config

        def clear_cache(**kwargs):
            invalidate_public_config()

        for model in self.get_models():
            post_save.connect(clear_cache, sender=model, dispatch_uid=f"website-save-{model.__name__}")
            post_delete.connect(clear_cache, sender=model, dispatch_uid=f"website-delete-{model.__name__}")
