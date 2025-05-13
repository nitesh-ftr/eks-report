from kubernetes import client, config
from tabulate import tabulate
import pandas as pd
import jinja2
import datetime
from datetime import timezone
import humanize
import psutil
import time

# [Previous HTML_TEMPLATE style section remains the same, add these additional styles]
HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>Kubernetes Cluster Report</title>
    <style>
        /* [Previous styles remain the same] */
        .status-running {
            color: #28a745;
            font-weight: bold;
        }
        .status-pending {
            color: #ffc107;
            font-weight: bold;
        }
        .status-failed {
            color: #dc3545;
            font-weight: bold;
        }
        .metric-box {
            background-color: #f8f9fa;
            padding: 10px;
            border-radius: 5px;
            margin: 5px 0;
        }
        .high-restart {
            color: #dc3545;
            font-weight: bold;
        }
        .resource-usage {
            display: inline-block;
            padding: 3px 8px;
            border-radius: 3px;
            background-color: #e9ecef;
            margin: 2px;
        }
    </style>
</head>
<!-- [Rest of the HTML template remains the same] -->
"""

def get_pod_metrics(core_v1):
    try:
        api = client.CustomObjectsApi()
        metrics = api.list_cluster_custom_object(
            group="metrics.k8s.io",
            version="v1beta1",
            plural="pods"
        )
        pod_metrics = {}
        for pod in metrics['items']:
            name = pod['metadata']['name']
            namespace = pod['metadata']['namespace']
            containers = pod['containers']
            
            pod_metrics[f"{namespace}/{name}"] = {
                'cpu': sum(int(container['usage']['cpu'].rstrip('n')) for container in containers),
                'memory': sum(int(container['usage']['memory'].rstrip('M').rstrip('Ki')) for container in containers)
            }
        return pod_metrics
    except Exception as e:
        print(f"Error fetching metrics: {e}")
        return {}

def get_age(creation_timestamp):
    if creation_timestamp:
        creation_time = creation_timestamp.replace(tzinfo=timezone.utc)
        age = datetime.datetime.now(timezone.utc) - creation_time
        return humanize.naturaltime(age)
    return "Unknown"

def get_workload_details(core_v1, apps_v1):
    workload_data = []
    pod_metrics = get_pod_metrics(core_v1)
    
    try:
        deployments = apps_v1.list_deployment_for_all_namespaces().items
        
        for deploy in deployments:
            namespace = deploy.metadata.namespace
            name = deploy.metadata.name
            
            # Get pods for this deployment
            label_selector = ','.join([f"{k}={v}" for k, v in deploy.spec.selector.match_labels.items()])
            pods = core_v1.list_namespaced_pod(
                namespace=namespace,
                label_selector=label_selector
            ).items

            for pod in pods:
                pod_name = pod.metadata.name
                pod_status = pod.status.phase
                
                # Container details
                containers_status = []
                restart_count = 0
                container_images = []
                
                for container in pod.status.container_statuses if pod.status.container_statuses else []:
                    restart_count += container.restart_count
                    container_images.append(container.image)
                    state = "Unknown"
                    if container.state.running:
                        state = "Running"
                    elif container.state.waiting:
                        state = f"Waiting ({container.state.waiting.reason})"
                    elif container.state.terminated:
                        state = f"Terminated ({container.state.terminated.reason})"
                    containers_status.append(f"{container.name}: {state}")

                # Resource usage
                metrics_key = f"{namespace}/{pod_name}"
                cpu_usage = "N/A"
                memory_usage = "N/A"
                if metrics_key in pod_metrics:
                    cpu_usage = f"{pod_metrics[metrics_key]['cpu'] / 1000000:.1f}m"
                    memory_usage = f"{pod_metrics[metrics_key]['memory'] / 1024:.1f}Mi"

                # Node affinity and tolerations
                affinity = pod.spec.affinity
                node_affinity = "None"
                if affinity and affinity.node_affinity:
                    node_affinity = str(affinity.node_affinity)
                
                tolerations = pod.spec.tolerations
                tolerations_list = []
                if tolerations:
                    for toleration in tolerations:
                        tolerations_list.append(f"key={toleration.key}, effect={toleration.effect}")

                workload_data.append({
                    'Namespace': namespace,
                    'Deployment': name,
                    'Pod Name': pod_name,
                    'Status': pod_status,
                    'Containers Status': '\n'.join(containers_status),
                    'Restart Count': restart_count,
                    'Age': get_age(pod.metadata.creation_timestamp),
                    'Last Modified': pod.metadata.creation_timestamp.strftime("%Y-%m-%d %H:%M:%S UTC"),
                    'CPU Usage': cpu_usage,
                    'Memory Usage': memory_usage,
                    'Node': pod.spec.node_name or "Not scheduled",
                    'Images': '\n'.join(container_images),
                    'Node Affinity': node_affinity,
                    'Tolerations': ', '.join(tolerations_list) if tolerations_list else "None",
                    'Node Selector': str(pod.spec.node_selector) if pod.spec.node_selector else "None"
                })
            
    except Exception as e:
        print(f"Error fetching workload details: {e}")
    
    return workload_data

def format_memory(memory_bytes):
    """Convert memory bytes to human readable format"""
    for unit in ['B', 'Ki', 'Mi', 'Gi']:
        if memory_bytes < 1024:
            return f"{memory_bytes:.1f}{unit}"
        memory_bytes /= 1024
    return f"{memory_bytes:.1f}Ti"

def get_node_resource_usage(core_v1):
    try:
        api = client.CustomObjectsApi()
        metrics = api.list_cluster_custom_object(
            group="metrics.k8s.io",
            version="v1beta1",
            plural="nodes"
        )
        node_metrics = {}
        for node in metrics['items']:
            name = node['metadata']['name']
            node_metrics[name] = {
                'cpu': int(node['usage']['cpu'].rstrip('n')),
                'memory': int(node['usage']['memory'].rstrip('Ki'))
            }
        return node_metrics
    except Exception as e:
        print(f"Error fetching node metrics: {e}")
        return {}

def get_node_details(core_v1):
    node_details = {}
    node_metrics = get_node_resource_usage(core_v1)
    
    try:
        nodes = core_v1.list_node().items
        for node in nodes:
            node_name = node.metadata.name
            metrics = node_metrics.get(node_name, {})
            
            allocatable = node.status.allocatable
            capacity = node.status.capacity
            
            node_details[node_name] = {
                'labels': node.metadata.labels,
                'taints': node.spec.taints if node.spec.taints else [],
                'cpu_capacity': capacity['cpu'],
                'memory_capacity': format_memory(int(capacity['memory'].rstrip('Ki')) * 1024),
                'cpu_allocatable': allocatable['cpu'],
                'memory_allocatable': format_memory(int(allocatable['memory'].rstrip('Ki')) * 1024),
                'cpu_usage': f"{metrics.get('cpu', 0) / 1000000:.1f}m" if metrics else "N/A",
                'memory_usage': format_memory(metrics.get('memory', 0) * 1024) if metrics else "N/A",
                'conditions': {cond.type: cond.status for cond in node.status.conditions},
                'creation_time': node.metadata.creation_timestamp,
                'age': get_age(node.metadata.creation_timestamp)
            }
    except Exception as e:
        print(f"Error fetching node details: {e}")
    return node_details

def generate_report():
    # Connect to cluster
    core_v1, apps_v1 = connect_to_cluster()
    if not core_v1 or not apps_v1:
        return
    
    # Get details
    node_details = get_node_details(core_v1)
    workload_data = get_workload_details(core_v1, apps_v1)
    
    if workload_data:
        # Generate reports
        df = pd.DataFrame(workload_data)
        
        # Console output
        print("\n=== Cluster Report ===")
        # print(tabulate(df, headers='keys', tablefmt='grid', showindex=False))
        
        # Excel report
        df.to_excel('kubernetes_report.xlsx', index=False)
        print("\nExcel report has been saved to 'kubernetes_report.xlsx'")
        
        # HTML report
        generate_html_report(node_details, workload_data)
        print("HTML report has been saved to 'kubernetes_report.html'")

def connect_to_cluster():
    try:
        config.load_kube_config()
        return client.CoreV1Api(), client.AppsV1Api()
    except Exception as e:
        print(f"Error connecting to cluster: {e}")
        return None, None
def generate_html_report(node_details, workload_data):
    try:
        template = jinja2.Template(HTML_TEMPLATE)
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        workload_headers = workload_data[0].keys() if workload_data else []
        
        html_content = template.render(
            timestamp=timestamp,
            node_details=node_details,
            workload_data=workload_data,
            workload_headers=workload_headers
        )
        
        with open('kubernetes_report.html', 'w', encoding='utf-8') as f:
            f.write(html_content)
            
        print("\nHTML report has been generated as 'kubernetes_report.html'")
    except Exception as e:
        print(f"Error generating HTML report: {e}")

if __name__ == "__main__":
    generate_report()
