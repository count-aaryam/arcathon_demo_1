"""Create and seed the CMDB SQLite database."""
from __future__ import annotations
import argparse, pathlib, sqlite3, uuid

CLASSES = {
    'cmdb_ci': ('CI', None), 'cmdb_ci_hardware': ('Hardware','cmdb_ci'), 'cmdb_ci_computer': ('Computer','cmdb_ci_hardware'), 'cmdb_ci_server': ('Server','cmdb_ci_computer'),
    'cmdb_ci_linux_server': ('LinuxServer','cmdb_ci_server'), 'cmdb_ci_win_server': ('WindowsServer','cmdb_ci_server'), 'cmdb_ci_unix_server': ('UnixServer','cmdb_ci_server'), 'cmdb_ci_esx_server': ('ESXServer','cmdb_ci_server'),
    'cmdb_ci_netgear': ('Netgear','cmdb_ci_hardware'), 'cmdb_ci_ip_switch': ('Switch','cmdb_ci_netgear'), 'cmdb_ci_ip_router': ('Router','cmdb_ci_netgear'), 'cmdb_ci_ip_firewall': ('Firewall','cmdb_ci_netgear'), 'cmdb_ci_lb': ('LoadBalancer','cmdb_ci_netgear'), 'cmdb_ci_storage_device': ('StorageDevice','cmdb_ci_hardware'), 'cmdb_ci_rack': ('Rack','cmdb_ci_hardware'),
    'cmdb_ci_network_adapter': ('NetworkAdapter','cmdb_ci'), 'cmdb_ci_ip_address': ('IPAddress','cmdb_ci'), 'cmdb_ci_vm_object': ('VMObject','cmdb_ci'), 'cmdb_ci_vm_instance': ('VirtualMachine','cmdb_ci_vm_object'), 'cmdb_ci_vmware_instance': ('VMwareInstance','cmdb_ci_vm_instance'), 'cmdb_ci_cluster': ('Cluster','cmdb_ci'), 'cmdb_ci_kubernetes_cluster': ('KubernetesCluster','cmdb_ci_cluster'), 'cmdb_ci_cloud_service_account': ('CloudServiceAccount','cmdb_ci'),
    'cmdb_ci_appl': ('Application','cmdb_ci'), 'cmdb_ci_app_server': ('AppServer','cmdb_ci_appl'), 'cmdb_ci_app_server_tomcat': ('Tomcat','cmdb_ci_app_server'), 'cmdb_ci_web_server': ('WebServer','cmdb_ci_appl'), 'cmdb_ci_db_instance': ('DatabaseInstance','cmdb_ci_appl'), 'cmdb_ci_db_postgresql_instance': ('PostgreSQL','cmdb_ci_db_instance'), 'cmdb_ci_db_mysql_instance': ('MySQL','cmdb_ci_db_instance'), 'cmdb_ci_db_mssql_instance': ('MSSQL','cmdb_ci_db_instance'), 'cmdb_ci_db_ora_instance': ('Oracle','cmdb_ci_db_instance'), 'cmdb_ci_business_app': ('BusinessApplication','cmdb_ci'), 'cmdb_ci_business_capability': ('BusinessCapability','cmdb_ci'),
    'cmdb_ci_service': ('Service','cmdb_ci'), 'cmdb_ci_service_business': ('BusinessService','cmdb_ci_service'), 'cmdb_ci_service_auto': ('ApplicationService','cmdb_ci_service'), 'cmdb_ci_service_technical': ('TechnicalService','cmdb_ci_service'), 'cmdb_ci_service_discovered': ('DiscoveredService','cmdb_ci_service'), 'service_offering': ('ServiceOffering','cmdb_ci_service')}
CHOICES = [('cmdb_ci','operational_status',str(x),y) for x,y in [(1,'Operational'),(2,'Non-Operational'),(3,'Repair in Progress'),(6,'Retired')]] + [('cmdb_ci','install_status',str(x),y) for x,y in [(1,'Installed'),(3,'In maintenance'),(7,'Retired')]] + [('cmdb_ci','business_criticality',f'{x} - {y}',f'{x} - {y}') for x,y in [(1,'most critical'),(2,'high'),(3,'medium'),(4,'least critical')]]
REL = ['Depends on::Used by','Runs on::Runs','Hosted on::Hosts','Contains::Contained by','Connects to::Connected by','Virtualized by::Virtualizes','Members::Member of','Cluster of::Cluster','Uses::Used by','Provides::Provided by','Consumes::Consumed by','Sends data to::Receives data from','Stored on::Stores','Instantiates::Instantiated by','IP Connection::IP Connection','Allocated to::Allocated from','Powered by::Powers','Located in::Houses','Defines resources for::Gets resources from','Registered on::Has registered']
def main() -> None:
    p=argparse.ArgumentParser(); p.add_argument('--db',default='cmdb.db'); p.add_argument('--force',action='store_true'); a=p.parse_args(); path=pathlib.Path(a.db)
    if a.force and path.exists(): path.unlink()
    con=sqlite3.connect(path); con.execute('PRAGMA foreign_keys=ON')
    con.executescript(pathlib.Path(__file__).with_name('schema.sql').read_text(encoding='utf8'))
    con.executemany('INSERT INTO sys_db_object(name,label,super_class) VALUES (?,?,?)', [(k,*v) for k,v in CLASSES.items()])
    con.executemany('INSERT INTO sys_choice VALUES (?,?,?,?)', CHOICES)
    con.executemany('INSERT INTO cmdb_rel_type VALUES (?,?,?,?)', [(uuid.uuid4().hex,n,*n.split('::')) for n in REL])
    con.commit(); print('initialized', path, 'tables=', con.execute("SELECT count(*) FROM sqlite_master WHERE type='table'").fetchone()[0]); con.close()
if __name__=='__main__': main()
