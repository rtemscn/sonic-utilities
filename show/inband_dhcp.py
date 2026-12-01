import click
import tabulate
from swsscommon.swsscommon import ConfigDBConnector

INBAND_DHCP_TABLE = 'INBAND_DHCP'


def connect_to_cfg_db():
    config_db = ConfigDBConnector()
    config_db.connect()
    return config_db


#
# 'inband-dhcp' group ("show inband-dhcp")
#

@click.group(name='inband-dhcp')
def inband_dhcp():
    """Show in-band management DHCP client configuration on data ports"""
    pass


@inband_dhcp.command()
def summary():
    """Show the in-band management DHCP client status"""
    config_db = connect_to_cfg_db()

    inband_table = config_db.get_table(INBAND_DHCP_TABLE)
    interface_table = config_db.get_table('INTERFACE')

    rows = []
    for port, data in sorted(inband_table.items()):
        enabled = data.get('enabled') == 'true'
        prefix = next((key[1] for key in interface_table
                       if isinstance(key, tuple) and len(key) == 2 and key[0] == port), None)
        rows.append((port, 'yes' if enabled else 'no', prefix or ''))

    header = ('Port', 'In-band DHCP client', 'Address')
    click.echo("In-band management DHCP client:")
    if not rows:
        click.echo("")
        click.echo("  No in-band DHCP client configured")
        return
    click.echo("")
    click.echo(tabulate(rows, header, tablefmt='simple'))
