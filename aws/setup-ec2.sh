#!/bin/bash
set -e

# PhoenixScalper Cloud - EC2 Bootstrap Script
# Runs on first boot via user-data

# Update system
apt update -y
apt upgrade -y

# Install Docker
apt install -y docker.io
systemctl enable --now docker

# Install docker-compose plugin
apt install -y docker-compose-plugin

# Install NFS client (for EFS mount)
apt install -y nfs-common

# Create EFS mount point
mkdir -p /mnt/efs/phoenix-data

# Get EFS filesystem ID from tag or parameter
# Replace <EFS_FS_ID> with your actual EFS filesystem ID
# Or use AWS CLI: aws efs describe-file-systems --query "FileSystems[?Tags[?Key=='Name' && Value=='PhoenixScalperData']].FileSystemId" --output text
EFS_FS_ID="<EFS_FS_ID>"

# Get region from instance metadata
REGION=$(curl -s http://169.254.169.254/latest/meta-data/placement/region)

# Mount EFS
if [ "$EFS_FS_ID" != "<EFS_FS_ID>" ]; then
  echo "${EFS_FS_ID}.efs.${REGION}.amazonaws.com:/ /mnt/efs/phoenix-data nfs4 nfsvers=4.1,rsize=1048576,wsize=1048576,hard,timeo=600,retrans=2,noresvport,_netdev 0 0" >> /etc/fstab
  mount -a
fi

# Create data subdirectories
mkdir -p /mnt/efs/phoenix-data/logs
mkdir -p /mnt/efs/phoenix-data/backtest_results
mkdir -p /mnt/efs/phoenix-data/plot

# Clone repo
cd /home/ubuntu
apt install -y git
git clone https://github.com/NkhekheRepository/PhoenixScalper-cloud.git
cd PhoenixScalper-cloud
chown -R ubuntu:ubuntu .

echo "EC2 bootstrap complete"
