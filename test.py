from kubernetes import client, config
from tabulate import tabulate
import pandas as pd
import jinja2
import datetime
from datetime import timezone
import humanize
import psutil
import time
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
            color: #333;
             height: 100%;
        }
        .container {
            max-width: 1400px;
            margin: 0 auto;
            background-color: white;
            padding: 20px;
            border-radius: 8px;
            box-shadow: 0 2px 5px rgba(0,0,0,0.1);
        }
        h1, h2, h3 {
            color: #2c3e50;
            border-bottom: 2px solid #eee;
            padding-bottom: 10px;
            margin-top: 20px;
        }
        /* Table container styles */
.table-wrapper {
    position: relative;
    width: 100%;
    margin: 20px 0;
    background: white;
    border-radius: 8px;
    box-shadow: 0 2px 5px rgba(0,0,0,0.1);
}

.table-scroll {
    overflow-x: auto;
    overflow-y: auto;
    max-height: 70vh; /* Adjust this value to control table height */
    margin-bottom: 20px;
}

/* Table styles */
table {
    width: 100%;
    border-collapse: collapse;
    table-layout: fixed;
    margin: 0;
}

/* Header styles */
thead th {
    position: sticky;
    top: 0;
    background: #f8f9fa;
    z-index: 1;
    font-weight: bold;
    text-align: left;
    padding: 12px;
    border: 1px solid #dee2e6;
    box-shadow: 0 2px 2px rgba(0,0,0,0.1);
}

/* Cell styles */
td {
    padding: 12px;
    border: 1px solid #dee2e6;
    vertical-align: top;
    word-wrap: break-word;
    min-width: 100px; /* Minimum width for all columns */
}

/* Column width definitions */
.col-xs { min-width: 80px; max-width: 80px; }
.col-sm { min-width: 120px; max-width: 120px; }
.col-md { min-width: 150px; max-width: 150px; }
.col-lg { min-width: 200px; max-width: 200px; }
.col-xl { min-width: 250px; max-width: 250px; }

/* Cell content styles */
.cell-content {
    max-height: 100px;
    overflow: hidden;
    position: relative;
}

.cell-content.expandable {
    cursor: pointer;
}

.cell-content.expanded {
    max-height: none;
}

/* Tooltip styles */
.tooltip {
    position: relative;
}

.tooltip:hover::after {
    content: attr(data-tooltip);
    position: absolute;
    bottom: 100%;
    left: 0;
    background: #333;
    color: white;
    padding: 5px 10px;
    border-radius: 4px;
    font-size: 12px;
    white-space: pre-wrap;
    max-width: 300px;
    z-index: 1000;
}

/* Status colors */
.status-running { color: #28a745; }
.status-pending { color: #ffc107; }
.status-failed { color: #dc3545; }
.status-unknown { color: #6c757d; }

/* Resource usage badge */
.resource-badge {
    display: inline-block;
    padding: 2px 6px;
    background: #e9ecef;
    border-radius: 3px;
    font-family: monospace;
    font-size: 12px;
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
            background-color: white;
        }
        .label-item {
            margin: 5px 0;
            padding: 5px 10px;
            background-color: #e9ecef;
            border-radius: 15px;
            display: inline-block;
            margin-right: 5px;
            font-size: 12px;
        }
        .taint-item {
            margin: 5px 0;
            padding: 5px 10px;
            background-color: #fff3cd;
            border-radius: 15px;
            display: inline-block;
            margin-right: 5px;
            font-size: 12px;
        }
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
        .status-unknown {
            color: #6c757d;
            font-weight: bold;
        }
        .metric-box {
            background-color: #f8f9fa;
            padding: 10px;
            border-radius: 5px;
            margin: 5px 0;
            display: inline-block;
            min-width: 150px;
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
            font-family: monospace;
        }
        .node-metrics {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 10px;
            margin: 10px 0;
        }
        .metric-title {
            font-weight: bold;
            color: #495057;
        }
        .metric-value {
            font-family: monospace;
            color: #0066cc;
        }
        .filter-button {
            padding: 8px 16px;
            margin-right: 10px;
            border: none;
            border-radius: 4px;
            background-color: #007bff;
            color: white;
            cursor: pointer;
        }
        .filter-button:hover {
            background-color: #0056b3;
        }
        .filter-controls {
    margin: 20px 0;
    padding: 10px;
    background-color: #f8f9fa;
    border-radius: 5px;
}
.filter-button:hover {
    background-color: #007bff;
    color: white;
}

.filter-button.active {
    background-color: #007bff;
    color: white;
}
    </style>
</head>
<body>
    <div class="container">
        <h1>Kubernetes Cluster Report</h1>
        <div class="timestamp">Generated on: {{ timestamp }}</div>

        <div class="section">
            <h2>Cluster Summary</h2>
            <div class="summary-box">
                <p>Total Nodes: {{ node_details|length }}</p>
                <p>Total Pods: {{ workload_data|length }}</p>
                <p>Namespaces: {{ workload_data|map(attribute='Namespace')|unique|list|length }}</p>
            </div>
        </div>
        </div>
        <div class="container">
        <div class="section">
            <h2>Node Details</h2>
            {% for node_name, details in node_details.items() %}
            <div class="node-info">
                <h3>Node: {{ node_name }}</h3>
                
                <div class="node-metrics">
                    <div class="metric-box">
                        <div class="metric-title">CPU Capacity:</div>
                        <div class="metric-value">{{ details.cpu_capacity }}</div>
                    </div>
                    <div class="metric-box">
                        <div class="metric-title">CPU Usage:</div>
                        <div class="metric-value">{{ details.cpu_usage }}</div>
                    </div>
                    <div class="metric-box">
                        <div class="metric-title">Memory Capacity:</div>
                        <div class="metric-value">{{ details.memory_capacity }}</div>
                    </div>
                    <div class="metric-box">
                        <div class="metric-title">Memory Usage:</div>
                        <div class="metric-value">{{ details.memory_usage }}</div>
                    </div>
                    <div class="metric-box">
                        <div class="metric-title">Age:</div>
                        <div class="metric-value">{{ details.age }}</div>
                    </div>
                </div>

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

                <h4>Conditions:</h4>
                {% for type, status in details.conditions.items() %}
                <div class="label-item">{{ type }}: {{ status }}</div>
                {% endfor %}
            </div>
            {% endfor %}
        </div>

        <div class="section">
    <h2>Workload Details</h2>
    <div class="filter-controls">
        <button onclick="filterByType('all')" class="filter-button" data-type="all">Show All</button>
        <button onclick="filterByType('Deployment')" class="filter-button" data-type="Deployment">Show Deployments</button>
        <button onclick="filterByType('DaemonSet')" class="filter-button" data-type="DaemonSet">Show DaemonSets</button>
    </div>
    
    <div class="table-wrapper">
        <div class="table-scroll">
            <table>
                <thead>
                    <tr>
                        {% for header in workload_headers %}
                        <th class="
                            {%- if header in ['Status', 'Restart Count'] -%}
                                col-xs
                            {%- elif header in ['Namespace', 'Type', 'Age'] -%}
                                col-lg
                            {%- elif header in ['Name', 'CPU Usage', 'Memory Usage', 'Node'] -%}
                                col-md
                            {%- elif header in ['Pod Name', 'Creation Time'] -%}
                                col-lg
                            {%- else -%}
                                col-xl
                            {%- endif -%}
                        ">{{ header }}</th>
                        {% endfor %}
                    </tr>
                </thead>
                <tbody>
                    {% for row in workload_data %}
                    <tr>
                        {% for header in workload_headers %}
                        <td class="
                            {%- if header in ['Status', 'Restart Count'] -%}
                                col-xs
                            {%- elif header in ['Namespace', 'Type', 'Age'] -%}
                                col-lg
                            {%- elif header in ['Name', 'CPU Usage', 'Memory Usage', 'Node'] -%}
                                col-md
                            {%- elif header in ['Pod Name', 'Creation Time'] -%}
                                col-lg
                            {%- else -%}
                                col-xl
                            {%- endif -%}
                        ">
                            <div class="cell-content {% if row[header]|string|length > 50 %}expandable{% endif %}"
                                 {% if row[header]|string|length > 50 %}data-tooltip="{{ row[header] }}"{% endif %}>
                                {% if header == 'Status' %}
                                    <span class="status-{{ row[header]|lower }}">{{ row[header] }}</span>
                                {% elif header == 'Restart Count' and row[header] > 5 %}
                                    <span class="high-restart">{{ row[header] }}</span>
                                {% elif header in ['CPU Usage', 'Memory Usage', 'CPU Request', 'CPU Limit', 'Memory Request', 'Memory Limit'] %}
                                    <span class="resource-badge">{{ row[header] }}</span>
                                {% else %}
                                    {{ row[header] }}
                                {% endif %}
                            </div>
                        </td>
                        {% endfor %}
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>
    </div>
</div>

    </div>
#     <script>
# function filterByType(type) {
#     const rows = document.querySelectorAll('table tbody tr');
#     rows.forEach(row => {
#         const cells = row.getElementsByTagName('td');
#         const typeCell = cells[1]; // Make sure this index matches the 'Type' column position
        
#         if (type === 'all' || (typeCell && typeCell.textContent.trim() === type)) {
#             row.style.display = '';
#         } else {
#             row.style.display = 'none';
#         }
#     });

#     // Update active state of buttons
#     const buttons = document.querySelectorAll('.filter-button');
#     buttons.forEach(button => {
#         if (button.getAttribute('data-type') === type) {
#             button.classList.add('active');
#         } else {
#             button.classList.remove('active');
#         }
#     });
# }

# // Initialize counters for each type
# function updateTypeCounts() {
#     const rows = document.querySelectorAll('table tbody tr');
#     let counts = {
#         'all': 0,
#         'Deployment': 0,
#         'DaemonSet': 0
#     };
    
#     rows.forEach(row => {
#         const cells = row.getElementsByTagName('td');
#         const type = cells[1].textContent.trim();
#         counts[type]++;
#         counts['all']++;
#     });

#     // Update button text with counts
#     document.querySelectorAll('.filter-button').forEach(button => {
#         const type = button.getAttribute('data-type');
#         const count = counts[type] || 0;
#         button.textContent = `${button.getAttribute('data-label')} (${count})`;
#     });
# }

# // Call this when page loads
# document.addEventListener('DOMContentLoaded', function() {
#     updateTypeCounts();
# });
# </script>
<script>
document.addEventListener('DOMContentLoaded', function() {
    // Handle expandable cells
    document.querySelectorAll('.cell-content.expandable').forEach(cell => {
        cell.addEventListener('click', function() {
            this.classList.toggle('expanded');
        });
    });

    // Initialize tooltips for long content
    document.querySelectorAll('[data-tooltip]').forEach(element => {
        element.classList.add('tooltip');
    });

    // Update table height based on window size
    function updateTableHeight() {
        const tableScroll = document.querySelector('.table-scroll');
        const windowHeight = window.innerHeight;
        const tableTop = tableScroll.getBoundingClientRect().top;
        const maxHeight = windowHeight - tableTop - 40; // 40px padding
        tableScroll.style.maxHeight = `${maxHeight}px`;
    }

    // Call on load and window resize
    updateTableHeight();
    window.addEventListener('resize', updateTableHeight);
});

function filterByType(type) {
    const rows = document.querySelectorAll('table tbody tr');
    rows.forEach(row => {
        const typeCell = row.querySelector('td:nth-child(2)');
        if (type === 'all' || (typeCell && typeCell.textContent.trim() === type)) {
            row.style.display = '';
        } else {
            row.style.display = 'none';
        }
    });

    // Update active button state
    document.querySelectorAll('.filter-button').forEach(button => {
        if (button.getAttribute('data-type') === type) {
            button.classList.add('active');
        } else {
            button.classList.remove('active');
        }
    });
}
</script>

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
                'cpu': sum(int(container['usage']['cpu'].rstrip('n').rstrip('u')) for container in containers),
                'memory': sum(int(container['usage']['memory'].rstrip('Ki').rstrip('M')) for container in containers)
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

def format_memory(memory_bytes):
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
                'memory': int(node['usage']['memory'].rstrip('Ki').rstrip('M'))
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

def get_pod_details(pod, pod_metrics, workload_type, workload_name):
    pod_name = pod.metadata.name
    namespace = pod.metadata.namespace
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

    # Get resource requests and limits
    resources = {}
    for container in pod.spec.containers:
        if container.resources:
            for resource_type in ['requests', 'limits']:
                resource_dict = getattr(container.resources, resource_type, None)
                if resource_dict:
                    for resource_name, value in resource_dict.items():
                        key = f"{resource_type}_{resource_name}"
                        if value.endswith('m'):  # CPU values
                            resources[key] = resources.get(key, 0) + int(value.rstrip('m'))
                        elif value.endswith('Mi'):  # Memory values
                            resources[key] = resources.get(key, 0) + int(value.rstrip('Mi'))

    # Get tolerations
    tolerations = []
    if pod.spec.tolerations:
        for toleration in pod.spec.tolerations:
            tol_effect = toleration.effect if toleration.effect else ""
            tol_key = toleration.key if toleration.key else ""
            tolerations.append(f"{tol_key}:{tol_effect}")

    return {
        'Namespace': namespace,
        'Type': workload_type,
        'Name': workload_name,
        'Pod Name': pod_name,
        'Status': pod_status,
        'Containers Status': '\n'.join(containers_status),
        'Restart Count': restart_count,
        'Age': get_age(pod.metadata.creation_timestamp),
        'Creation Time': pod.metadata.creation_timestamp.strftime("%Y-%m-%d %H:%M:%S UTC"),
        'CPU Usage': cpu_usage,
        'Memory Usage': memory_usage,
        'CPU Request': f"{resources.get('requests_cpu', 'N/A')}m" if 'requests_cpu' in resources else 'N/A',
        'CPU Limit': f"{resources.get('limits_cpu', 'N/A')}m" if 'limits_cpu' in resources else 'N/A',
        'Memory Request': f"{resources.get('requests_memory', 'N/A')}Mi" if 'requests_memory' in resources else 'N/A',
        'Memory Limit': f"{resources.get('limits_memory', 'N/A')}Mi" if 'limits_memory' in resources else 'N/A',
        'Node': pod.spec.node_name or "Not scheduled",
        'Images': '\n'.join(container_images),
        'Tolerations': ', '.join(tolerations) if tolerations else "None",
        'Node Selector': str(pod.spec.node_selector) if pod.spec.node_selector else "None"
    }

def get_workload_details(core_v1, apps_v1):
    workload_data = []
    pod_metrics = get_pod_metrics(core_v1)
    
    try:
        # Get Deployment pods
        deployments = apps_v1.list_deployment_for_all_namespaces().items
        for deploy in deployments:
            namespace = deploy.metadata.namespace
            name = deploy.metadata.name
            
            label_selector = ','.join([f"{k}={v}" for k, v in deploy.spec.selector.match_labels.items()])
            pods = core_v1.list_namespaced_pod(
                namespace=namespace,
                label_selector=label_selector
            ).items
            
            for pod in pods:
                workload_data.append(get_pod_details(pod, pod_metrics, 'Deployment', name))

        # Get DaemonSet pods
        daemonsets = apps_v1.list_daemon_set_for_all_namespaces().items
        for ds in daemonsets:
            namespace = ds.metadata.namespace
            name = ds.metadata.name
            
            label_selector = ','.join([f"{k}={v}" for k, v in ds.spec.selector.match_labels.items()])
            pods = core_v1.list_namespaced_pod(
                namespace=namespace,
                label_selector=label_selector
            ).items
            
            for pod in pods:
                workload_data.append(get_pod_details(pod, pod_metrics, 'DaemonSet', name))

        # Sort by namespace and type
        workload_data.sort(key=lambda x: (x['Namespace'], x['Type'], x['Name']))
        
    except Exception as e:
        print(f"Error fetching workload details: {e}")
    
    return workload_data

def generate_html_report(node_details, workload_data):
    try:
        template = jinja2.Template(HTML_TEMPLATE)
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")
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
    print("Connecting to Kubernetes cluster...")
    core_v1, apps_v1 = connect_to_cluster()
    if not core_v1 or not apps_v1:
        return
    
    print("Fetching node details...")
    node_details = get_node_details(core_v1)
    
    print("Fetching workload details...")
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
    else:
        print("No workload data found in the cluster")

if __name__ == "__main__":
    generate_report()
