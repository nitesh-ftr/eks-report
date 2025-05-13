from kubernetes import client, config
from tabulate import tabulate
from collections import defaultdict
import pandas as pd
import jinja2
import datetime
import os

# HTML Template
HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>Kubernetes Cluster Report</title>
    <style>
        body {
            font-family: Arial, sans-serif;
            margin: 20px;
            background-color: #f5f5f5;
        }
        .container {
            background-color: white;
            padding: 20px;
            border-radius: 5px;
            box-shadow: 0 2px 5px rgba(0,0,0,0.1);
        }
        h1, h2 {
            color: #333;
            border-bottom: 2px solid #eee;
            padding-bottom: 10px;
        }
        table {
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
            background-color: white;
        }
        th, td {
            padding: 12px;
            text-align: left;
            border: 1px solid #ddd;
        }
        th {
            background-color: #f8f9fa;
            font-weight: bold;
        }
        tr:nth-child(even) {
            background-color: #f8f9fa;
        }
        tr:hover {
            background-color: #f2f2f2;
        }
        .timestamp {
            color: #666;
            font-style: italic;
            margin-bottom: 20px;
        }
        .node-info {
            margin: 20px 0;
            padding: 15px;
            border: 1px solid #ddd;
            border-radius: 5px;
        }
        .label-item {
            margin: 5px 0;
            padding: 5px;
            background-color: #e9ecef;
            border-radius: 3px;
            display: inline-block;
            margin-right: 5px;
        }
        .taint-item {
            margin: 5px 0;
            padding: 5px;
            background-color: #fff3cd;
            border-radius: 3px;
            display: inline-block;
            margin-right: 5px;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>Kubernetes Cluster Report</h1>
        <div class="timestamp">Generated on: {{ timestamp }}</div>

        <h2>Node Details</h2>
        {% for node_name, details in node_details.items() %}
        <div class="node-info">
            <h3>Node: {{ node_name }}</h3>
            <h4>Labels:</h4>
            {% for key, value in details.labels.items() %}
            <div class="label-item">{{ key }}: {{ value }}</div>
            {% endfor %}
            
            <h4>Taints:</h4>
            {% if details.taints %}
                {% for taint in details.taints %}
                <div class="taint-item">{{ taint.key }}: {{ taint.effect }}</div>
                {% endfor %}
            {% else %}
                <div>No taints</div>
            {% endif %}
        </div>
        {% endfor %}

        <h2>Workload Details</h2>
        <table>
            <thead>
                <tr>
                    {% for header in workload_headers %}
                    <th>{{ header }}</th>
                    {% endfor %}
                </tr>
            </thead>
            <tbody>
                {% for row in workload_data %}
                <tr>
                    {% for header in workload_headers %}
                    <td>{{ row[header] }}</td>
                    {% endfor %}
                </tr>
                {% endfor %}
            </tbody>
        </table>
    </div>
</body>
</html>
"""

def connect_to_cluster():
    try:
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
        deployments = apps_v1.list_deployment_for_all_namespaces().items
        
        for deploy in deployments:
            namespace = deploy.metadata.namespace
            name = deploy.metadata.name
            replicas = deploy.spec.replicas
            
            pod_template = deploy.spec.template
            containers = pod_template.spec.containers
            images = [container.image for container in containers]
            
            affinity = pod_template.spec.affinity
            node_affinity = "None"
            if affinity and affinity.node_affinity:
                node_affinity = str(affinity.node_affinity)
            
            tolerations = pod_template.spec.tolerations
            tolerations_list = []
            if tolerations:
                for toleration in tolerations:
                    tolerations_list.append(f"key={toleration.key}, effect={toleration.effect}")
            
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
        # Convert to pandas DataFrame for console and Excel output
        df = pd.DataFrame(workload_data)
        
        # Print table to console
        print(tabulate(df, headers='keys', tablefmt='grid', showindex=False))
        
        # Generate Excel report
        df.to_excel('kubernetes_report.xlsx', index=False)
        print("\nExcel report has been saved to 'kubernetes_report.xlsx'")
        
        # Generate HTML report
        generate_html_report(node_details, workload_data)

if __name__ == "__main__":
    generate_report()
