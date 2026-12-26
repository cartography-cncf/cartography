# Subimage

```{toctree}
config
schema
```

The Subimage module ingests data from [Subimage](https://subimage.io), a managed
and enriched version of Cartography built by the same team.

## What is Subimage?

Subimage takes Cartography's infrastructure graph and adds a managed layer on top:
automated data collection, attack path analysis, vulnerability management,
compliance frameworks, and a natural language chatbot to query your graph.

It is fully managed, no infrastructure to maintain, no updates to handle.

## What does this module provide?

This module syncs Subimage metadata into your Cartography graph:

- **Tenant** information
- **Team members** configured in Subimage
- **API keys** provisioned in Subimage
- **Neo4j users** with access to the graph database
- **Enabled modules** (which integrations are active)
- **Compliance frameworks** being tracked

This allows you to measure the **coverage** of your current Subimage configuration
directly from your graph and identify gaps in your integration setup.

## References

- [Subimage website](https://subimage.io)
- [What's the difference between Cartography and Subimage?](https://subimage.io/pricing)
