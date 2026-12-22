#!/bin/bash
aws ec2-instance-connect ssh   --instance-id i-00c1bb37bad8857fd   --connection-type eice   --os-user admin   --private-key-file app-instance-key.pem
