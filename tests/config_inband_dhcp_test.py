import os
import sys
import pytest
import mock
from importlib import reload

from click.testing import CliRunner
from utilities_common.db import Db

modules_path = os.path.join(os.path.dirname(__file__), "..")
test_path = os.path.join(modules_path, "tests")
sys.path.insert(0, modules_path)
sys.path.insert(0, test_path)
mock_db_path = os.path.join(test_path, "inband_dhcp_input")


class TestInbandDhcp(object):
    @pytest.fixture(scope="class", autouse=True)
    def setup_class(cls):
        print("SETUP")
        os.environ['UTILITIES_UNIT_TESTING'] = "1"
        import config.main as config
        reload(config)
        yield
        print("TEARDOWN")
        os.environ["UTILITIES_UNIT_TESTING"] = "0"
        from .mock_tables import dbconnector
        dbconnector.dedicated_dbs = {}

    @pytest.fixture(autouse=True)
    def setup_db(self):
        from .mock_tables import dbconnector
        dbconnector.dedicated_dbs['CONFIG_DB'] = os.path.join(mock_db_path, "config_db.json")
        self.db = Db()
        self.obj = {'config_db': self.db.cfgdb}
        yield

    def _invoke(self, get_cmd_module, group, command, args):
        (config, show) = get_cmd_module
        runner = CliRunner()
        with mock.patch('utilities_common.cli.run_command') as mock_run_command:
            result = runner.invoke(
                config.config.commands["interface"].commands[group].commands[command],
                args, obj=self.obj)
            return result, mock_run_command

    def test_enable_ok(self, get_cmd_module):
        result, mock_run_command = self._invoke(get_cmd_module, "inband-dhcp", "enable", ["Ethernet1"])
        print(result.exit_code, result.output)
        assert result.exit_code == 0
        assert "In-band DHCP client enabled on Ethernet1" in result.output
        calls = [c.args[0] for c in mock_run_command.call_args_list]
        assert ['interfaces-render.sh'] in calls
        assert ['ifup', 'Ethernet1'] in calls

    def test_enable_with_static_ip_fails(self, get_cmd_module):
        result, _ = self._invoke(get_cmd_module, "inband-dhcp", "enable", ["Ethernet2"])
        print(result.exit_code, result.output)
        assert result.exit_code != 0
        assert "Static IP 192.168.0.2/24 is configured on Ethernet2" in result.output

    def test_enable_portchannel_member_fails(self, get_cmd_module):
        result, _ = self._invoke(get_cmd_module, "inband-dhcp", "enable", ["Ethernet3"])
        print(result.exit_code, result.output)
        assert result.exit_code != 0
        assert "is a member of a portchannel" in result.output

    def test_enable_relay_source_fails(self, get_cmd_module):
        result, _ = self._invoke(get_cmd_module, "inband-dhcp", "enable", ["Ethernet5"])
        print(result.exit_code, result.output)
        assert result.exit_code != 0
        assert "DHCP relay is configured on Ethernet5" in result.output

    def test_enable_second_port_fails(self, get_cmd_module):
        # Ethernet4 is already enabled in the fixture
        result, _ = self._invoke(get_cmd_module, "inband-dhcp", "enable", ["Ethernet4"])
        print(result.exit_code, result.output)
        assert result.exit_code == 0

        result, _ = self._invoke(get_cmd_module, "inband-dhcp", "enable", ["Ethernet1"])
        print(result.exit_code, result.output)
        assert result.exit_code != 0
        assert "already enabled on Ethernet4" in result.output

    def test_enable_non_ethernet_fails(self, get_cmd_module):
        result, _ = self._invoke(get_cmd_module, "inband-dhcp", "enable", ["PortChannel1"])
        print(result.exit_code, result.output)
        assert result.exit_code != 0
        assert "only supported on physical Ethernet ports" in result.output

    def test_enable_unknown_port_fails(self, get_cmd_module):
        result, _ = self._invoke(get_cmd_module, "inband-dhcp", "enable", ["Ethernet99"])
        print(result.exit_code, result.output)
        assert result.exit_code != 0
        assert "Interface Ethernet99 does not exist" in result.output

    def test_disable_ok(self, get_cmd_module):
        self.db.cfgdb.set_entry('INBAND_DHCP', 'Ethernet4', {'enabled': 'true'})
        result, mock_run_command = self._invoke(get_cmd_module, "inband-dhcp", "disable", ["Ethernet4"])
        print(result.exit_code, result.output)
        assert result.exit_code == 0
        assert "In-band DHCP client disabled on Ethernet4" in result.output
        calls = [c.args[0] for c in mock_run_command.call_args_list]
        assert ['ifdown', 'Ethernet4'] in calls
        assert ['interfaces-render.sh'] in calls
        assert ['ip', 'link', 'set', 'dev', 'Ethernet4', 'up'] in calls

    def test_ip_add_on_enabled_port_fails(self, get_cmd_module):
        self.db.cfgdb.set_entry('INBAND_DHCP', 'Ethernet4', {'enabled': 'true'})
        (config, show) = get_cmd_module
        runner = CliRunner()
        with mock.patch('utilities_common.cli.run_command'):
            result = runner.invoke(
                config.config.commands["interface"].commands["ip"].commands["add"],
                ["Ethernet4", "192.168.1.1/24"], obj=self.obj)
            print(result.exit_code, result.output)
        assert result.exit_code != 0
        assert "In-band DHCP client is enabled on Ethernet4" in result.output

    def test_disable_pc_member_port_ok(self, get_cmd_module):
        # Ethernet3 is a portchannel member in the fixture; a legacy flag on
        # it must still be clearable (membership blocks enable, not disable).
        self.db.cfgdb.set_entry('INBAND_DHCP', 'Ethernet3', {'enabled': 'true'})
        result, mock_run_command = self._invoke(get_cmd_module, "inband-dhcp", "disable", ["Ethernet3"])
        print(result.exit_code, result.output)
        assert result.exit_code == 0
        assert "In-band DHCP client disabled on Ethernet3" in result.output
        calls = [c.args[0] for c in mock_run_command.call_args_list]
        assert ['ifdown', 'Ethernet3'] in calls
        assert ['interfaces-render.sh'] in calls


class TestShowInbandDhcp(object):
    @pytest.fixture(scope="class", autouse=True)
    def setup_class(cls):
        os.environ['UTILITIES_UNIT_TESTING'] = "1"
        yield
        os.environ["UTILITIES_UNIT_TESTING"] = "0"
        from .mock_tables import dbconnector
        dbconnector.dedicated_dbs = {}

    def test_show_inband_dhcp(self, get_cmd_module):
        (config, show) = get_cmd_module
        runner = CliRunner()
        inband_table = {
            "Ethernet4": {"enabled": "true"},
        }
        interface_table = {
            ("Ethernet4", "192.168.0.4/24"): {},
        }
        mock_config_db = mock.Mock()
        mock_config_db.get_table.side_effect = (
            lambda table: inband_table if table == "INBAND_DHCP"
            else interface_table if table == "INTERFACE" else {})
        with mock.patch('show.inband_dhcp.connect_to_cfg_db', return_value=mock_config_db):
            result = runner.invoke(show.cli.commands["inband-dhcp"].commands["summary"])
            print(result.exit_code, result.output)
        assert result.exit_code == 0
        assert "Ethernet4" in result.output
        assert "192.168.0.4/24" in result.output

    def test_show_inband_dhcp_empty(self, get_cmd_module):
        (config, show) = get_cmd_module
        runner = CliRunner()
        mock_config_db = mock.Mock()
        mock_config_db.get_table.side_effect = lambda table: {}
        with mock.patch('show.inband_dhcp.connect_to_cfg_db', return_value=mock_config_db):
            result = runner.invoke(show.cli.commands["inband-dhcp"].commands["summary"])
            print(result.exit_code, result.output)
        assert result.exit_code == 0
        assert "No in-band DHCP client configured" in result.output
