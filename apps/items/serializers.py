from rest_framework import serializers
from apps.items.models import Item


class ItemCreateSerializer(serializers.Serializer):
    """
    Validates incoming data for:
    POST /organizations/{id}/item

    Expected request body:
    {
        "item_details": {
            "title": "Laptop",
            "price": 999,
            "color": "silver"
        }
    }

    We use plain Serializer (not ModelSerializer) because:
    - organization comes from the URL {id}
    - created_by comes from the authenticated user (request.user)
    - Only item_details comes from the request body
    """

    item_details = serializers.DictField(
        child=serializers.JSONField(),
        help_text="Any key-value pairs describing the item"
    )


class ItemSerializer(serializers.ModelSerializer):
    """
    Serializes an Item for:
    GET /organizations/{id}/items

    created_by_email is pulled from the related User model.
    read_only=True means this field only appears in responses,
    never in incoming request data.
    """

    created_by_email = serializers.EmailField(
        source="created_by.email",
        read_only=True
    )

    class Meta:
        model = Item
        fields = [
            "id",
            "details",
            "created_by_email",
            "created_at",
        ]