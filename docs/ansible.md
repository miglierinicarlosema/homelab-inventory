# Ansible Infrastructure Automation

## Architecture

- Control node: development workstation.
- Managed node: Linux homelab server.
- Transport: SSH.
- Authentication: existing SSH credentials.

## Inventory

Copy the example inventory:

    cp ansible/inventories/hosts.example.yml ansible/inventories/hosts.local.yml

Configure the actual host address, SSH user and Python interpreter.

The local inventory is excluded from Git.

## Connectivity test

    ansible homelab -i ansible/inventories/hosts.local.yml -m ansible.builtin.ping

## Infrastructure diagnostics

    ansible-playbook -i ansible/inventories/hosts.local.yml ansible/playbooks/diagnostics.yml

The playbook validates:

- Server identity.
- Operating system and hardware facts.
- Docker service availability.
- FastAPI readiness.
- PostgreSQL connectivity.

No privilege escalation or infrastructure configuration
changes are required.

## Validation

Initial execution:

    ok=7 changed=0 unreachable=0 failed=0

## Roadmap

- Infrastructure diagnostics.
- Container health validation.
- Automated backup verification.
- Controlled application deployments.
- Package maintenance and provisioning.
