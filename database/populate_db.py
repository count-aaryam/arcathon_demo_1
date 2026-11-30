from __future__ import annotations
import argparse, random, sqlite3, uuid
from datetime import datetime, timedelta

def sid(r): return ''.join(r.choice('0123456789abcdef') for _ in range(32))
def main():
 p=argparse.ArgumentParser(); p.add_argument('--db',default='cmdb.db'); p.add_argument('--seed',type=int,default=42); p.add_argument('--scale',choices=['small','medium','large'],default='small'); a=p.parse_args(); r=random.Random(a.seed); now=datetime(2025,1,1)
 c=sqlite3.connect(a.db); c.execute('PRAGMA foreign_keys=ON'); q=lambda: now.strftime('%Y-%m-%d %H:%M:%S'); ids={}; ins=lambda t,cols,rows:c.executemany(f"INSERT INTO {t} ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})",rows)
 def new(k): ids[k]=sid(r); return ids[k]
 company=new('company'); ins('core_company',['sys_id','name','country','customer'],[(company,'Acme Corporation','US',1)])
 locs=[]
 for n in ['United States','Canada']:
  x=new('loc'+n); locs.append(x); ins('cmn_location',['sys_id','name','country','company'],[(x,n,n,company)])
 d=new('dc1'); ins('cmn_location',['sys_id','name','city','country','parent','company'],[(d,'DC-Toronto','Toronto','Canada',locs[1],company)])
 cc=new('cc'); ins('cmn_cost_center',['sys_id','name'],[(cc,'Technology')]); dep=new('dep'); ins('cmn_department',['sys_id','name','company'],[(dep,'Platform Engineering',company)])
 users=[]
 for i in range(5):
  x=new('u'+str(i)); users.append(x); ins('sys_user',['sys_id','name','user_name','email','title','department','location','company','manager'],[(x,['Asha Rao','Ben Cole','Chen Li','Divya Shah','Evan Stone'][i],f'user{i}','user{i}@acme.example','Engineer',dep,locs[i%2],company,users[0] if i else None)])
 group=new('group'); ins('sys_user_group',['sys_id','name','manager'],[(group,'Platform Support',users[0])]); ins('sys_user_grmember',['sys_id','user','"group"'],[(new('gm'+str(i)),u,group) for i,u in enumerate(users)])
 model=new('model'); ins('cmdb_model',['sys_id','name','manufacturer'],[(model,'Dell PowerEdge',company)])
 def ci(cls,name,loc=None,status='1',support=True,extra=()):
  x=new(name); common=(x,name,cls,status,'1','Production','server',name,'SN-'+x[:8],'AT-'+x[:8],None,name+'.acme.example',None,'Synthetic',q(),users[1],group if support else None,group if support else None,users[0],users[2],company,company,company,cc,dep,loc or locs[0],model,q(),q())
  ins('cmdb_ci',['sys_id','name','sys_class_name','operational_status','install_status','environment','category','short_description','serial_number','asset_tag','ip_address','fqdn','mac_address','discovery_source','last_discovered','assigned_to','assignment_group','support_group','owned_by','managed_by','company','manufacturer','vendor','cost_center','department','location','model_id','sys_created_on','sys_updated_on'],[common])
  chain=[]; cur=cls
  while cur: chain.append(cur); cur=c.execute('SELECT super_class FROM sys_db_object WHERE name=?',(cur,)).fetchone()[0]
  for t in reversed(chain):
   if t == 'cmdb_ci':
    continue
   cols=['sys_id']; vals=[x]
   if t=='cmdb_ci_computer': cols += ['os','os_version','cpu_count','cpu_core_count','ram_mb','disk_space_gb','virtual']; vals += ['Linux','5.15',8,16,32768,500,0]
   if t=='cmdb_ci_appl': cols += ['version','tcp_port','install_directory']; vals += ['1.0',8080,'/opt/app']
   if t=='cmdb_ci_service': cols += ['service_classification','business_criticality','used_for']; vals += ['Technical',r.choice(['1 - most critical','2 - high','3 - medium','4 - least critical']),'Production']
   ins(t,cols,[vals])
  return x
 n={'small':3,'medium':12,'large':60}[a.scale]; services=[]
 for i in range(n):
  bs=ci('cmdb_ci_service_business',f'BusinessService-{i}'); services.append(bs); off=ci('service_offering',f'Order Offering {i}',locs[i%2]); c.execute('UPDATE service_offering SET parent=? WHERE sys_id=?',(bs,off)); appsvc=ci('cmdb_ci_service_auto',f'ApplicationService-{i}'); app=ci('cmdb_ci_business_app',f'BusinessApplication-{i}'); lb=ci('cmdb_ci_lb',f'f5-lb-{i:02d}'); tom=ci('cmdb_ci_app_server_tomcat',f'Tomcat@lnx-app-{i:02d}'); web=ci('cmdb_ci_web_server',f'web-{i:02d}'); db=ci('cmdb_ci_db_postgresql_instance',f'orders-pg@lnx-db-{i:02d}'); linux=ci('cmdb_ci_linux_server',f'lnx-app-{i:02d}',locs[i%2]); vm=ci('cmdb_ci_vmware_instance',f'vm-app-{i:02d}',locs[i%2]); esx=ci('cmdb_ci_esx_server',f'esx-tor-{i:02d}',locs[i%2]); sw=ci('cmdb_ci_ip_switch',f'tor-core-sw-{i:02d}',locs[i%2]); fw=ci('cmdb_ci_ip_firewall',f'fw-{i:02d}',locs[i%2]); rack=ci('cmdb_ci_rack',f'rack-{i:02d}',locs[i%2]);
  typ={x:c.execute('SELECT sys_id FROM cmdb_rel_type WHERE name=?',(x,)).fetchone()[0] for x in ['Depends on::Used by','Runs on::Runs','Hosted on::Hosts','Contains::Contained by','Connects to::Connected by','Virtualized by::Virtualizes','Members::Member of','Cluster of::Cluster','Uses::Used by','Provides::Provided by','Consumes::Consumed by','Sends data to::Receives data from','Stored on::Stores','Instantiates::Instantiated by','IP Connection::IP Connection','Allocated to::Allocated from','Powered by::Powers','Located in::Houses','Defines resources for::Gets resources from','Registered on::Has registered']}
  edges=[(off,appsvc,'Depends on::Used by'),(app,appsvc,'Consumes::Consumed by'),(appsvc,lb,'Depends on::Used by'),(appsvc,db,'Depends on::Used by'),(lb,tom,'Depends on::Used by'),(lb,web,'Depends on::Used by'),(tom,db,'Depends on::Used by'),(tom,linux,'Runs on::Runs'),(db,linux,'Runs on::Runs'),(linux,vm,'Virtualized by::Virtualizes'),(vm,esx,'Registered on::Has registered'),(vm,rack,'Located in::Houses'),(esx,sw,'Connects to::Connected by'),(sw,fw,'Connects to::Connected by'),(lb,tom,'Hosted on::Hosts'),(bs,off,'Contains::Contained by'),(esx,vm,'Members::Member of'),(esx,vm,'Cluster of::Cluster'),(appsvc,db,'Uses::Used by'),(db,appsvc,'Provides::Provided by'),(web,db,'Sends data to::Receives data from'),(db,vm,'Stored on::Stores'),(app,tom,'Instantiates::Instantiated by'),(sw,fw,'IP Connection::IP Connection'),(vm,rack,'Allocated to::Allocated from'),(esx,sw,'Powered by::Powers'),(esx,rack,'Defines resources for::Gets resources from')]
  ins('cmdb_rel_ci',['sys_id','parent','child','type','sys_created_on'],[(sid(r),x,y,typ[z],q()) for x,y,z in edges]); ins('svc_ci_assoc',['sys_id','service_id','ci_id'],[(sid(r),bs,x) for x in [appsvc,app,lb,tom,db,linux,vm,esx]])
  if i<2: c.execute('UPDATE cmdb_ci SET support_group=NULL WHERE sys_id=?',(linux,))
  if i==0: c.execute('UPDATE cmdb_ci SET operational_status=2 WHERE sys_id=?',(db,))
 orphan=ci('cmdb_ci_cloud_service_account','orphan-saas')
 c.commit(); print('populated',a.scale,'CIs=',c.execute('SELECT count(*) FROM cmdb_ci').fetchone()[0]); c.close()
if __name__=='__main__': main()
