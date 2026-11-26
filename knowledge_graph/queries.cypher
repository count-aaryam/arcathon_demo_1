// Q1: services affected if a CI fails
MATCH (s:Service)-[:DEPENDS_ON|RUNS_ON|HOSTED_ON|VIRTUALIZED_BY|REGISTERED_ON|CONTAINS|USES|CONSUMES|CLUSTER_OF|STORED_ON|LOCATED_IN*1..8]->(c:CI {name:$ci}) RETURN DISTINCT s.name AS service,s.business_criticality AS criticality ORDER BY criticality;
// Q2: technology stack under an application service
MATCH (s:ApplicationService {name:$svc})-[:DEPENDS_ON|RUNS_ON|HOSTED_ON|VIRTUALIZED_BY|REGISTERED_ON|CONTAINS|USES|CONSUMES|CLUSTER_OF|STORED_ON|LOCATED_IN|CONNECTS_TO*1..8]->(c:CI) RETURN DISTINCT c.name AS ci,c.sys_class_name AS class ORDER BY class;
// Q3: shortest service-to-CI path
MATCH p=shortestPath((s:Service {name:$svc})-[*..10]->(c:CI {name:$ci})) RETURN [n IN nodes(p)|n.name] AS path;
// Q4: application to hypervisor
MATCH (a:Application)-[:RUNS_ON]->(srv:Server)-[:VIRTUALIZED_BY]->(vm:VirtualMachine)-[:REGISTERED_ON]->(h:ESXServer) RETURN a.name AS application,srv.name AS server,vm.name AS vm,h.name AS hypervisor;
// Q5: CSDM service chain and owner
MATCH (bs:BusinessService)<-[:OFFERING_OF]-(so:ServiceOffering)-[:DEPENDS_ON]->(as:ApplicationService) OPTIONAL MATCH (ba:BusinessApplication)-[:CONSUMES|INSTANTIATES]->(as) OPTIONAL MATCH (ba)-[:IT_APPLICATION_OWNER]->(owner:User) RETURN bs.name AS business_service,so.name AS offering,as.name AS app_service,ba.name AS business_app,owner.name AS owner;
// Q6: business applications without an application service
MATCH (ba:BusinessApplication) WHERE NOT (ba)-[:CONSUMES|INSTANTIATES]->(:ApplicationService) RETURN ba.name AS business_app,ba.number AS apm_number;
// Q7: infrastructure count below critical services
MATCH (s:Service)-[:DEPENDS_ON|RUNS_ON|HOSTED_ON|VIRTUALIZED_BY|REGISTERED_ON|CONTAINS|USES|CONSUMES|CLUSTER_OF|STORED_ON|LOCATED_IN*1..8]->(c:CI) WHERE s.business_criticality STARTS WITH '1' RETURN s.name AS service,count(DISTINCT c) AS cis_underneath ORDER BY cis_underneath DESC;
// Q8: paged support groups and members
MATCH (s:Service {name:$svc})-[:DEPENDS_ON|RUNS_ON|HOSTED_ON*0..8]->(c:CI)-[:SUPPORTED_BY]->(g:Group) OPTIONAL MATCH (u:User)-[:MEMBER_OF]->(g) RETURN g.name AS group,collect(DISTINCT c.name) AS cis,collect(DISTINCT u.name) AS members;
// Q9: person ownership and support impact
MATCH (u:User {name:$person}) OPTIONAL MATCH (c:CI)-[r:OWNED_BY|MANAGED_BY|ASSIGNED_TO|IT_APPLICATION_OWNER]->(u) OPTIONAL MATCH (g:Group)-[:MANAGED_BY]->(u) RETURN collect(DISTINCT c.name+' ('+type(r)+')') AS direct,collect(DISTINCT g.name) AS groups_managed;
// Q10: CI workload by support group and class
MATCH (c:CI)-[:SUPPORTED_BY]->(g:Group) RETURN g.name AS group,c.sys_class_name AS class,count(*) AS cis ORDER BY group,cis DESC;
// Q11: single points of failure
MATCH (s:Service)-[:DEPENDS_ON|RUNS_ON|HOSTED_ON|VIRTUALIZED_BY|REGISTERED_ON|CONTAINS|USES|CONSUMES|CLUSTER_OF|STORED_ON|LOCATED_IN*1..8]->(c:CI) WHERE NOT c:Service WITH c,count(DISTINCT s) AS services WHERE services>1 RETURN c.name AS ci,c.sys_class_name AS class,services ORDER BY services DESC LIMIT 20;
// Q12: locations spanned by each application service
MATCH (s:ApplicationService)-[:DEPENDS_ON|RUNS_ON|HOSTED_ON|VIRTUALIZED_BY|REGISTERED_ON|CONTAINS|USES|CONSUMES|CLUSTER_OF|STORED_ON|LOCATED_IN*1..8]->(c:CI)-[:LOCATED_AT]->(l:Location) WITH s,collect(DISTINCT l.name) AS locations RETURN s.name AS service,locations,size(locations)=1 AS single_site;
// Q13: non-operational dependencies
MATCH (s:Service)-[:DEPENDS_ON|RUNS_ON|HOSTED_ON|VIRTUALIZED_BY|REGISTERED_ON|CONTAINS|USES|CONSUMES|CLUSTER_OF|STORED_ON|LOCATED_IN*1..8]->(c:CI) WHERE c.operational_status <> 'Operational' RETURN DISTINCT s.name AS service,c.name AS ci,c.operational_status AS status;
// Q14: operating systems
MATCH (s:Server) RETURN s.os AS os,s.os_version AS version,count(*) AS servers ORDER BY servers DESC;
// Q15: hardware models and manufacturers
MATCH (h:Hardware)-[:HAS_MODEL]->(m:ProductModel) OPTIONAL MATCH (m)-[:MANUFACTURED_BY]->(co:Company) RETURN co.name AS manufacturer,m.name AS model,count(h) AS units;
// Q16: CIs rolled up through location hierarchy
MATCH (c:CI)-[:LOCATED_AT]->(:Location)-[:PART_OF*0..5]->(l:Location) RETURN l.name AS location,count(DISTINCT c) AS cis ORDER BY cis DESC;
// Q17: IP to host
MATCH (ip:IPAddress {name:$ip})-[:ASSIGNED_TO_ADAPTER]->(nic:NetworkAdapter)-[:ADAPTER_OF]->(host:CI) RETURN ip.name AS ip,nic.name AS adapter,nic.mac_address AS mac,host.name AS host;
// Q18: operational CIs without support group
MATCH (c:CI) WHERE c.operational_status='Operational' AND NOT (c)-[:SUPPORTED_BY]->() RETURN c.sys_class_name AS class,count(*) AS cis ORDER BY cis DESC;
// Q19: orphan CIs
MATCH (c:CI) WHERE NOT (c)-[:DEPENDS_ON|RUNS_ON|HOSTED_ON|VIRTUALIZED_BY|REGISTERED_ON|CONTAINS|USES|CONSUMES|CLUSTER_OF|STORED_ON|LOCATED_IN|CONNECTS_TO|INCLUDES_CI|ADAPTER_OF|ASSIGNED_TO_ADAPTER|OFFERING_OF]-() RETURN c.sys_class_name AS class,c.name AS ci;
// Q20: referenced-but-unloaded stubs
MATCH (n {stub:true}) RETURN labels(n) AS kind,n.sys_id AS sys_id,n.name AS name;
// Q21: unmapped relationship types and classes outside the mapping
MATCH ()-[e]->() WHERE e.mapped=false RETURN 'relationship' AS kind,e.snow_type AS name,count(*) AS n UNION ALL MATCH (c:CI) WHERE c.sys_class_name IS NOT NULL AND NOT c.sys_class_name IN $mapped_tables RETURN 'class' AS kind,c.sys_class_name AS name,count(*) AS n;
// Q22: full-text CI search
CALL db.index.fulltext.queryNodes('ci_search',$text) YIELD node,score RETURN node.name AS ci,labels(node) AS kind,score LIMIT 10;
// Layer summary
MATCH (n) UNWIND labels(n) AS layer WITH layer,count(*) AS total WHERE layer IN ['BusinessLayer','ApplicationLayer','InfrastructureLayer','OrganizationLayer'] RETURN layer,total ORDER BY layer;
