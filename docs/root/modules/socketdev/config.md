# Socket.dev Configuration

## Authentication

Create an API token in the Socket.dev dashboard under **Settings > API
Tokens**. See [Socket.dev API
Tokens](https://docs.socket.dev/docs/api-keys) for details.

## Required Permissions

Cartography requires a Socket.dev API token with these org scopes:

- `repo:list`
- `dependencies:list`
- `alerts:list`
- `fixes:list`

Organization discovery requires authentication but no additional token scope.
Cartography does not require create, edit, or delete scopes.

To add a scope to an existing token, choose **Edit scopes** from the token's
menu. The token itself does not change.

## Configure Cartography

Store the token in an environment variable and pass that variable's name with
`--socketdev-token-env-var`.

## Run Cartography

```bash
export SOCKETDEV_TOKEN="<token>"

cartography --socketdev-token-env-var SOCKETDEV_TOKEN --selected-modules socketdev
```
