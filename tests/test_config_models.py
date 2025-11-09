"""Tests for configuration models."""

from htb_admin.config import (
    APIConfig,
    AutomationConfig,
    CacheConfig,
    Config,
    HooksConfig,
    HostsConfig,
    NotificationsConfig,
    PreferencesConfig,
)


class TestAPIConfig:
    """Tests for APIConfig model."""

    def test_api_config_defaults(self):
        """Test APIConfig default values."""
        config = APIConfig()

        assert config.base_url == "https://labs.hackthebox.com/api/v4"
        assert config.timeout == 30

    def test_api_config_custom_values(self):
        """Test APIConfig with custom values."""
        config = APIConfig(
            base_url="https://custom.api.com",
            timeout=60,
        )

        assert config.base_url == "https://custom.api.com"
        assert config.timeout == 60


class TestHostsConfig:
    """Tests for HostsConfig model."""

    def test_hosts_config_defaults(self):
        """Test HostsConfig default values."""
        config = HostsConfig()

        assert config.auto_update is True
        assert config.backup_enabled is True

    def test_hosts_config_custom_values(self):
        """Test HostsConfig with custom values."""
        config = HostsConfig(
            auto_update=False,
            backup_enabled=False,
        )

        assert config.auto_update is False
        assert config.backup_enabled is False


class TestPreferencesConfig:
    """Tests for PreferencesConfig model."""

    def test_preferences_config_defaults(self):
        """Test PreferencesConfig default values."""
        config = PreferencesConfig()

        assert config.output_format == "table"
        assert config.color_output is True

    def test_preferences_config_custom_values(self):
        """Test PreferencesConfig with custom values."""
        config = PreferencesConfig(
            output_format="json",
            color_output=False,
        )

        assert config.output_format == "json"
        assert config.color_output is False


class TestHooksConfig:
    """Tests for HooksConfig model."""

    def test_hooks_config_defaults(self):
        """Test HooksConfig default values."""
        config = HooksConfig()

        assert config.enabled is True
        assert config.post_spawn is None
        assert config.pre_stop is None
        assert config.post_submit is None
        assert config.timeout == 300

    def test_hooks_config_with_scripts(self):
        """Test HooksConfig with script paths."""
        config = HooksConfig(
            enabled=True,
            post_spawn="/path/to/post.sh",
            pre_stop="/path/to/pre_stop.sh",
        )

        assert config.post_spawn == "/path/to/post.sh"
        assert config.pre_stop == "/path/to/pre_stop.sh"


class TestAutomationConfig:
    """Tests for AutomationConfig model."""

    def test_automation_config_defaults(self):
        """Test AutomationConfig default values."""
        config = AutomationConfig()

        assert config.create_project_dir is True
        assert config.project_dir_template == "~/htb/machines/{machine_name}"
        assert "recon" in config.project_subdirs

    def test_automation_config_custom(self):
        """Test AutomationConfig with custom values."""
        config = AutomationConfig(
            create_project_dir=False,
            project_dir_template="/custom/path/{machine_name}",
            project_subdirs=["notes", "exploits"],
        )

        assert config.create_project_dir is False
        assert config.project_dir_template == "/custom/path/{machine_name}"
        assert config.project_subdirs == ["notes", "exploits"]


class TestCacheConfig:
    """Tests for CacheConfig model."""

    def test_cache_config_defaults(self):
        """Test CacheConfig default values."""
        config = CacheConfig()

        assert config.enabled is True
        assert config.ttl == 300

    def test_cache_config_custom_ttl(self):
        """Test CacheConfig with custom TTL."""
        config = CacheConfig(
            enabled=True,
            ttl=600,
        )

        assert config.ttl == 600


class TestNotificationsConfig:
    """Tests for NotificationsConfig model."""

    def test_notifications_config_defaults(self):
        """Test NotificationsConfig default values."""
        config = NotificationsConfig()

        assert config.enabled is True
        assert config.method == "desktop"
        assert config.on_spawn is True
        assert config.on_release is True

    def test_notifications_config_with_webhook(self):
        """Test NotificationsConfig with webhook."""
        config = NotificationsConfig(
            enabled=True,
            method="webhook",
            webhook_url="https://hooks.slack.com/services/xxx",
        )

        assert config.method == "webhook"
        assert config.webhook_url == "https://hooks.slack.com/services/xxx"


class TestConfig:
    """Tests for main Config model."""

    def test_config_defaults(self):
        """Test Config with all default values."""
        config = Config()

        assert isinstance(config.api, APIConfig)
        assert isinstance(config.hosts, HostsConfig)
        assert isinstance(config.preferences, PreferencesConfig)
        assert isinstance(config.hooks, HooksConfig)
        assert isinstance(config.automation, AutomationConfig)
        assert isinstance(config.cache, CacheConfig)
        assert isinstance(config.notifications, NotificationsConfig)
        assert config.vhosts == {}

    def test_config_with_vhosts(self):
        """Test Config with vhosts configured."""
        config = Config(
            vhosts={
                "testbox": ["app.testbox.htb", "admin.testbox.htb"],
                "anotherbox": ["api.anotherbox.htb"],
            }
        )

        assert "testbox" in config.vhosts
        assert "anotherbox" in config.vhosts
        assert "app.testbox.htb" in config.vhosts["testbox"]
        assert len(config.vhosts["testbox"]) == 2

    def test_config_with_custom_subconfigs(self):
        """Test Config with all custom subconfigs."""
        config = Config(
            api=APIConfig(base_url="https://custom.api.com", timeout=60),
            hosts=HostsConfig(auto_update=False),
            preferences=PreferencesConfig(output_format="json"),
            automation=AutomationConfig(create_project_dir=False),
        )

        assert config.api.base_url == "https://custom.api.com"
        assert config.hosts.auto_update is False
        assert config.preferences.output_format == "json"
        assert config.automation.create_project_dir is False

    def test_config_serialization(self):
        """Test that Config can be serialized to dict."""
        config = Config(
            vhosts={"testbox": ["app.testbox.htb"]},
        )

        config_dict = config.model_dump()

        assert isinstance(config_dict, dict)
        assert "api" in config_dict
        assert "hosts" in config_dict
        assert "preferences" in config_dict
        assert "vhosts" in config_dict
        assert config_dict["vhosts"]["testbox"] == ["app.testbox.htb"]

    def test_config_empty_vhosts(self):
        """Test Config with empty vhosts."""
        config = Config(vhosts={})

        assert config.vhosts == {}
        assert len(config.vhosts) == 0

    def test_config_partial_settings(self):
        """Test Config with only some settings changed."""
        config = Config(
            preferences=PreferencesConfig(color_output=False),
        )

        # Changed setting
        assert config.preferences.color_output is False
        # Default settings
        assert config.preferences.output_format == "table"
        assert config.api.base_url == "https://labs.hackthebox.com/api/v4"
