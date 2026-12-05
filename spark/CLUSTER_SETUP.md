# Spark cluster setup (Learner Lab, what we actually ran on 2026-11-20)

Master = existing EC2 `t3.large` (Ubuntu 24.04, 2 vCPU / 8 GB) with Spark 4.3.0 in `~/spark-4.3.0-bin-hadoop3` and OpenJDK 21. It only runs the Spark master + driver; 3 separate workers do the work.

All commands run **on the master** (it has the LabRole instance profile, so `uvx --from awscli aws ...` works without keys). SSH from your laptop with agent forwarding (`ssh-add <key.pem>; ssh -A <master>`) so the master can reach workers.

## 1. Launch 3 workers (same AMI / key / subnet / security group as master)
```bash
cat > /tmp/worker-userdata.sh <<'EOF'
#!/bin/bash
apt-get update -y && apt-get install -y openjdk-21-jdk-headless && touch /home/ubuntu/JAVA_READY
EOF
uvx --from awscli aws ec2 run-instances --region us-east-1 \
  --image-id ami-0f8a61b66d1accaee --instance-type t3.large --count 3 \
  --key-name <key-name> --subnet-id <master-subnet> --security-group-ids <master-sg> \
  --iam-instance-profile Name=LabInstanceProfile \
  --block-device-mappings "DeviceName=/dev/sda1,Ebs={VolumeSize=30,VolumeType=gp3}" \
  --user-data file:///tmp/worker-userdata.sh \
  --tag-specifications "ResourceType=instance,Tags=[{Key=Name,Value=final-spark-worker}]" \
  --query "Instances[].PrivateIpAddress" --output text
```
The security group needs an inbound "All traffic" rule whose source is the security group itself (ours: launch-wizard-2).

## 2. Spark config (master) and copy Spark to workers
```bash
cat > ~/spark-4.3.0-bin-hadoop3/conf/spark-env.sh <<'EOF'
export SPARK_MASTER_HOST=<master-private-ip>
export PYSPARK_PYTHON=/usr/bin/python3
export PYSPARK_DRIVER_PYTHON=/usr/bin/python3
EOF
~/spark-4.3.0-bin-hadoop3/sbin/start-master.sh
for ip in <w1> <w2> <w3>; do
  scp ~/spark-4.3.0-bin-hadoop3.tgz ubuntu@$ip:~ && ssh ubuntu@$ip "tar xzf spark-4.3.0-bin-hadoop3.tgz"
  scp ~/spark-4.3.0-bin-hadoop3/conf/spark-env.sh ubuntu@$ip:~/spark-4.3.0-bin-hadoop3/conf/
  ssh ubuntu@$ip "test -f ~/JAVA_READY && ~/spark-4.3.0-bin-hadoop3/sbin/start-worker.sh spark://<master-private-ip>:7077"
done
curl -s localhost:8080/json/ | grep -E 'aliveworkers|"cores"'   # expect 3 workers, 6 cores
```
All nodes use the system `/usr/bin/python3` (3.12.3) so driver and executors match.
For `spark/mllib_model.py` (pyspark.ml) install numpy on every node and pandas on the master:
`sudo apt-get install -y python3-numpy` (all nodes), `sudo apt-get install -y python3-pandas` (master).

## 3. Run
Copy the repo to the master (`rsync -az --exclude data --exclude .venv --exclude .git ./ <master>:~/dsan6000-final-project/`), then follow `spark/run_benchmarks.sh` (replicate → weak → strong) `spark/run_mllib.sh` (UTC pipeline + MLlib model at x1–x1000) and `spark/run_optimized.sh` (baseline vs `--optimized`). S3 access uses `--packages org.apache.hadoop:hadoop-aws:3.5.0` and the instance role.

## 4. Clean up
Terminate the workers when done (`aws ec2 terminate-instances --instance-ids ...`). Stopping the Learner Lab session stops the master but **not** S3 storage; delete `s3://<bucket>/final-project/fhir_x*` when no longer needed.
