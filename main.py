from kubernetes import client, config
from tabulate import tabulate
from collections import defaultdict
import pandas as pd

def connect_to_cluster():
    try:
        # Load kube config
        config.load_kube_config()
        return client.CoreV1Api(), client.AppsV1Api()
    except Exception as e:
        print(f"Error connecting to cluster: {e}")
        return None, None

def get_node_details(core_v1):
    node_details = {}
    try:
        nodes = core_v1.list_node().items
        for node in nodes:
            node_name = node.metadata.name
            node_details[node_name] = {
                'labels': node.metadata.labels,
                'taints': node.spec.taints if node.spec.taints else []
            }
    except Exception as e:
        print(f"Error fetching node details: {e}")
    return node_details

def get_workload_details(core_v1, apps_v1):
    workload_data = []
    
    try:
        # Get deployments from all namespaces
        deployments = apps_v1.list_deployment_for_all_namespaces().items
        
        for deploy in deployments:
            namespace = deploy.metadata.namespace
            name = deploy.metadata.name
            replicas = deploy.spec.replicas
            
            # Get pod template details
            pod_template = deploy.spec.template
            
            # Container images
            containers = pod_template.spec.containers
            images = [container.image for container in containers]
            
            # Node affinity
            affinity = pod_template.spec.affinity
            node_affinity = "None"
            if affinity and affinity.node_affinity:
                node_affinity = str(affinity.node_affinity)
            
            # Tolerations
            tolerations = pod_template.spec.tolerations
            tolerations_list = []
            if tolerations:
                for toleration in tolerations:
                    tolerations_list.append(f"key={toleration.key}, effect={toleration.effect}")
            
            # Node selector
            node_selector = pod_template.spec.node_selector if pod_template.spec.node_selector else "None"
            
            workload_data.append({
                'Namespace': namespace,
                'Name': name,
                'Replicas': replicas,
                'Images': ', '.join(images),
                'Node Affinity': node_affinity,
                'Tolerations': ', '.join(tolerations_list) if tolerations_list else "None",
                'Node Selector': str(node_selector)
            })
            
    except Exception as e:
        print(f"Error fetching workload details: {e}")
    
    return workload_data

def generate_report():
    # Connect to cluster
    core_v1, apps_v1 = connect_to_cluster()
    if not core_v1 or not apps_v1:
        return
    
    # Get node details
    print("\n=== Node Details ===")
    node_details = get_node_details(core_v1)
    for node_name, details in node_details.items():
        print(f"\nNode: {node_name}")
        print("Labels:")
        for key, value in details['labels'].items():
            print(f"  {key}: {value}")
        print("Taints:")
        for taint in details['taints']:
            print(f"  {taint.key}: {taint.effect}")
    
    # Get workload details and create table
    print("\n=== Workload Details ===")
    workload_data = get_workload_details(core_v1, apps_v1)
    
    if workload_data:
        # Convert to pandas DataFrame for better formatting
        df = pd.DataFrame(workload_data)
        
        # Print table
        print(tabulate(df, headers='keys', tablefmt='grid', showindex=False))
        
        # Optionally save to Excel
        df.to_excel('kubernetes_report.xlsx', index=False)
        print("\nReport has been saved to 'kubernetes_report.xlsx'")

if __name__ == "__main__":
    generate_report()
