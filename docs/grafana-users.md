# Grafana Users

TeamGPU uses Grafana's built-in user management. Keep self-registration disabled and create accounts as a Grafana server administrator.

## Create a Viewer

1. Sign in to Grafana as a server administrator.
2. Open **Administration** in the left menu.
3. Select **Users and access**, then **Users**.
4. Click **New user**.
5. Enter the name, email, username, and an initial password.
6. Click **Create user**.
7. Confirm the user has the **Viewer** role in the default organization.

Viewer is the recommended role for team members who only need to inspect GPU availability. Use Editor only for people who maintain dashboards. Reserve Grafana server administrator privileges for operators.

## Change or Disable an Account

Open **Administration > Users and access > Users**, select the user, and change the password, disable the account, or remove it. Disabling is preferable when access may be needed again.

Grafana's current user-management documentation is available at:

<https://grafana.com/docs/grafana/latest/administration/user-management/server-user-management/>
