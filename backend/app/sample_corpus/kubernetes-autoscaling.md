# Kubernetes Autoscaling Internals

## Horizontal Pod Autoscaler (HPA)
The Horizontal Pod Autoscaler adjusts the number of pod replicas in a Deployment or StatefulSet based on observed CPU utilization, memory utilization, or custom application metrics. By default, the HPA controller runs a reconciliation loop every 15 seconds (`--horizontal-pod-autoscaler-sync-period`).

The desired replica count is computed with the formula:
`desiredReplicas = ceil(currentReplicas * (currentMetricValue / desiredMetricValue))`

To avoid thrashing during bursty traffic, HPA applies a default tolerance of 10% (`--horizontal-pod-autoscaler-tolerance=0.1`). Scaling does not trigger when the ratio falls within `[0.9, 1.1]`.

## Stabilization Windows and Scale-Down Policies
HPA v2 introduces configurable `behavior` rules for both `scaleUp` and `scaleDown`. The default `scaleDown` stabilization window is 300 seconds (5 minutes), meaning the controller chooses the highest recommended replica count observed over the last 5 minutes before shrinking a deployment. For `scaleUp`, the default stabilization window is 0 seconds so workloads react rapidly to traffic spikes.

## Vertical Pod Autoscaler (VPA) and KEDA
While HPA scales horizontally across pod counts, Vertical Pod Autoscaler (VPA) right-sizes container CPU and memory requests based on historical usage percentiles. Running HPA and VPA together on the same CPU or memory metric causes conflicting feedback loops; instead, pair VPA with HPA on custom metrics such as queue depth or requests per second.

For event-driven workloads such as Kafka consumers or SQS queues, KEDA (Kubernetes Event-driven Autoscaling) extends HPA with external scalers and supports scaling deployments all the way down to zero replicas when idle.

## Cluster Autoscaler Interaction
When HPA requests more pods than existing nodes can schedule, pods enter the `Pending` state. The Cluster Autoscaler detects unschedulable pods and provisions new worker nodes from the cloud provider node group. Scale-up latency typically ranges from 45 to 120 seconds due to VM boot and image pull times, so teams often run low-priority pause pods for overprovisioning headroom.
