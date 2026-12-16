from cartography.models.ontology.mapping.specs import OntologyFieldMapping
from cartography.models.ontology.mapping.specs import OntologyMapping
from cartography.models.ontology.mapping.specs import OntologyNodeMapping

# AIModel fields:
# _ont_name - The name/identifier of the AI/ML model
# _ont_provider - The vendor (e.g. "Anthropic", "Amazon", "Meta") when known,
#                 otherwise the cloud provider hosting the model ("aws", "gcp")
# _ont_status - Model lifecycle, normalized to the shared canonical set:
#               active, creating, failed, legacy, unknown. The raw provider value
#               stays on the source node's own status property.
# _ont_type - One of "foundation", "custom", "fine-tuned"

# AWS Bedrock ModelStatus (custom models)
_AWS_BEDROCK_CUSTOM_STATUS = {
    "Active": "active",
    "Creating": "creating",
    "Failed": "failed",
}

# AWS Bedrock FoundationModelLifecycle status
_AWS_BEDROCK_FOUNDATION_STATUS = {
    "ACTIVE": "active",
    "LEGACY": "legacy",
}

aws_mapping = OntologyMapping(
    module_name="aws",
    nodes=[
        OntologyNodeMapping(
            node_label="AWSBedrockFoundationModel",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="model_name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="provider", node_field="provider_name"
                ),
                OntologyFieldMapping(
                    ontology_field="status",
                    node_field="model_lifecycle_status",
                    special_handling="mapping",
                    extra={"map": _AWS_BEDROCK_FOUNDATION_STATUS},
                ),
                OntologyFieldMapping(
                    ontology_field="type",
                    node_field="",
                    special_handling="static_value",
                    extra={"value": "foundation"},
                ),
            ],
        ),
        OntologyNodeMapping(
            node_label="AWSBedrockCustomModel",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="model_name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="provider",
                    node_field="",
                    special_handling="static_value",
                    extra={"value": "aws"},
                ),
                OntologyFieldMapping(
                    ontology_field="status",
                    node_field="status",
                    special_handling="mapping",
                    extra={"map": _AWS_BEDROCK_CUSTOM_STATUS},
                ),
                OntologyFieldMapping(
                    ontology_field="type",
                    node_field="customization_type",
                    special_handling="mapping",
                    extra={
                        "map": {
                            "FINE_TUNING": "fine-tuned",
                            "CONTINUED_PRE_TRAINING": "custom",
                            "DISTILLATION": "custom",
                            "IMPORTED": "custom",
                        }
                    },
                ),
            ],
        ),
        OntologyNodeMapping(
            node_label="AWSSageMakerModel",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="model_name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="provider",
                    node_field="",
                    special_handling="static_value",
                    extra={"value": "aws"},
                ),
                # _ont_status: SageMaker models do not expose a lifecycle status field
                OntologyFieldMapping(
                    ontology_field="type",
                    node_field="",
                    special_handling="static_value",
                    extra={"value": "custom"},
                ),
            ],
        ),
    ],
)

gcp_mapping = OntologyMapping(
    module_name="gcp",
    nodes=[
        OntologyNodeMapping(
            node_label="GCPVertexAIModel",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="display_name", required=True
                ),
                OntologyFieldMapping(
                    ontology_field="provider",
                    node_field="",
                    special_handling="static_value",
                    extra={"value": "gcp"},
                ),
                # _ont_status: Vertex AI models do not expose a lifecycle status field
                OntologyFieldMapping(
                    ontology_field="type",
                    node_field="",
                    special_handling="static_value",
                    extra={"value": "custom"},
                ),
            ],
        ),
    ],
)

aibom_mapping = OntologyMapping(
    module_name="aibom",
    nodes=[
        # AIBOMComponent already attaches a conditional :AIModel label when
        # category="model" (see cartography/models/aibom/component.py). The
        # mapping below applies to every AIBOMComponent regardless of category;
        # for non-model components model_name is null so _ont_name will not be
        # set and the row will not surface in MATCH (m:AIModel) queries.
        # _ont_type is intentionally unmapped because most categories are not
        # models (agent, tool, memory, embedding, prompt).
        OntologyNodeMapping(
            node_label="AIBOMComponent",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="model_name", required=True
                ),
                OntologyFieldMapping(ontology_field="provider", node_field="framework"),
            ],
        ),
    ],
)

# Fireworks AI model state
_FIREWORKS_MODEL_STATUS = {
    "READY": "active",
    "UPLOADING": "creating",
}

# Fireworks AI model kind. Account-owned models are uploaded or trained by the
# customer, so none of them is a foundation model.
_FIREWORKS_MODEL_TYPE = {
    "HF_BASE_MODEL": "custom",
    "FLUMINA_BASE_MODEL": "custom",
    "CUSTOM_MODEL": "custom",
    "EMBEDDING_MODEL": "custom",
    "SNAPSHOT_MODEL": "custom",
    "HF_PEFT_ADDON": "fine-tuned",
    "HF_TEFT_ADDON": "fine-tuned",
    "FLUMINA_ADDON": "fine-tuned",
    "DRAFT_ADDON": "fine-tuned",
    "LIVE_MERGE": "fine-tuned",
}

fireworks_mapping = OntologyMapping(
    module_name="fireworks",
    nodes=[
        OntologyNodeMapping(
            node_label="FireworksModel",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name",
                    node_field="display_name",
                    special_handling="coalesce",
                    extra={"fields": ["model_id"]},
                    required=True,
                ),
                OntologyFieldMapping(
                    ontology_field="provider",
                    node_field="",
                    special_handling="static_value",
                    extra={"value": "fireworks"},
                ),
                OntologyFieldMapping(
                    ontology_field="status",
                    node_field="state",
                    special_handling="mapping",
                    extra={"map": _FIREWORKS_MODEL_STATUS},
                ),
                OntologyFieldMapping(
                    ontology_field="type",
                    node_field="kind",
                    special_handling="mapping",
                    extra={"map": _FIREWORKS_MODEL_TYPE},
                ),
            ],
        ),
    ],
)


baseten_mapping = OntologyMapping(
    module_name="baseten",
    nodes=[
        OntologyNodeMapping(
            node_label="BasetenModel",
            fields=[
                OntologyFieldMapping(
                    ontology_field="name", node_field="name", required=True
                ),
                # Baseten hosts the model; the model's original vendor is not reported.
                OntologyFieldMapping(
                    ontology_field="provider",
                    node_field="",
                    special_handling="static_value",
                    extra={"value": "baseten"},
                ),
                # The model endpoint does not report deployment status.
                # Model type is not mapped: Baseten does not say whether a model is a
                # foundation, custom, or fine-tuned model.
            ],
        ),
    ],
)


AIMODELS_ONTOLOGY_MAPPING: dict[str, OntologyMapping] = {
    "baseten": baseten_mapping,
    "fireworks": fireworks_mapping,
    "aws": aws_mapping,
    "gcp": gcp_mapping,
    "aibom": aibom_mapping,
}
