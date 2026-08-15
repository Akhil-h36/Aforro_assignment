from django.db.models import Q,Case,When,Value,IntegerField,Subquery,OuterRef,Exists

from rest_framework import generics
from rest_framework.pagination import PageNumberPagination

from apps.products.models import Product
from apps.stores.models import Inventory
from .serializers import ProductSearchSerializer

from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response


import hashlib
from django.core.cache import cache
from .cache import get_search_cache_version



from django.utils.decorators import method_decorator
from django_ratelimit.decorators import ratelimit



from drf_spectacular.utils import extend_schema, extend_schema_view, OpenApiParameter
from drf_spectacular.types import OpenApiTypes




SEARCH_CACHE_TTL = 60 * 5  # 5 minutes



class ProductSearchPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param ="page_size"
    max_page_size=100

@extend_schema_view(
    get=extend_schema(
        parameters=[
            OpenApiParameter("q", OpenApiTypes.STR, description="Keyword search across title, description, category name"),
            OpenApiParameter("category", OpenApiTypes.INT, description="Filter by category ID"),
            OpenApiParameter("min_price", OpenApiTypes.NUMBER, description="Minimum price"),
            OpenApiParameter("max_price", OpenApiTypes.NUMBER, description="Maximum price"),
            OpenApiParameter("store_id", OpenApiTypes.INT, description="Include inventory quantity for this store"),
            OpenApiParameter("in_stock", OpenApiTypes.BOOL, description="Filter by stock availability"),
            OpenApiParameter("sort", OpenApiTypes.STR, description="price | newest | relevance (default)"),
        ]
    )
)
class ProductSearchAPIView(generics.ListAPIView):
    serializer_class=ProductSearchSerializer
    pagination_class =ProductSearchPagination

    def get_queryset(self):
        params = self.request.query_params
        queryset = Product.objects.select_related("category")

        query = params.get("q", "").strip()
        if query:
            queryset = queryset.filter(
                Q(title__icontains=query)
                | Q(description__icontains=query)
                | Q(category__name__icontains=query)
            )

        category = params.get("category")
        if category:
            queryset = queryset.filter(category_id=category)

        min_price = params.get("min_price")
        if min_price:
            queryset = queryset.filter(price__gte=min_price)

        max_price = params.get("max_price")
        if max_price:
            queryset = queryset.filter(price__lte=max_price)

        store_id = params.get("store_id")
        if store_id:
            inventory_subquery = Inventory.objects.filter(
                store_id=store_id, product=OuterRef("pk")
            ).values("quantity")[:1]
            queryset = queryset.annotate(store_quantity=Subquery(inventory_subquery))

        in_stock = params.get("in_stock")
        if in_stock is not None:
            wants_in_stock = in_stock.lower() in ("true", "1", "yes")
            if store_id:
                if wants_in_stock:
                    queryset = queryset.filter(store_quantity__gt=0)
                else:
                    queryset = queryset.filter(Q(store_quantity__isnull=True) | Q(store_quantity=0))
            else:
                stock_exists = Inventory.objects.filter(product=OuterRef("pk"), quantity__gt=0)
                queryset = queryset.annotate(has_stock=Exists(stock_exists))
                queryset = queryset.filter(has_stock=wants_in_stock)

        sort = params.get("sort", "relevance")
        if sort == "price":
            queryset = queryset.order_by("price")
        elif sort == "newest":
            queryset = queryset.order_by("-created_at")
        else:  # relevance
            if query:
                queryset = queryset.annotate(
                    relevance=Case(
                        When(title__iexact=query, then=Value(4)),
                        When(title__istartswith=query, then=Value(3)),
                        When(title__icontains=query, then=Value(2)),
                        default=Value(1),
                        output_field=IntegerField(),
                    )
                ).order_by("-relevance", "-created_at")
            else:
                queryset = queryset.order_by("-created_at")

        return queryset


    def list(self, request, *args, **kwargs):
        version = get_search_cache_version()
        cache_key = "search:products:v{}:{}".format(
            version, hashlib.md5(request.get_full_path().encode()).hexdigest()
        )
        cached = cache.get(cache_key)
        if cached is not None:
            return Response(cached)

        response = super().list(request, *args, **kwargs)
        cache.set(cache_key, response.data, timeout=SEARCH_CACHE_TTL)
        return response
    




@extend_schema_view(
    get=extend_schema(
        parameters=[
            OpenApiParameter("q", OpenApiTypes.STR, description="Search prefix, minimum 3 characters", required=True),
        ]
    )
)
@method_decorator(ratelimit(key="ip", rate="20/m", method="GET", block=False), name="get")
class ProductAutocompleteAPIView(APIView):
    def get(self, request):
        query = request.query_params.get("q", "").strip()
        if len(query) < 3:
            return Response(
                {"detail": "Minimum 3 characters required for suggestions."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        candidates = (
            Product.objects.filter(
                Q(title__istartswith=query) | Q(title__icontains=query)
            )
            .annotate(
                match_rank=Case(
                    When(title__istartswith=query, then=Value(0)),
                    default=Value(1),
                    output_field=IntegerField(),
                )
            )
            .order_by("match_rank", "title")
            .values_list("title", flat=True)[:50]
        )

        suggestions = []
        for title in candidates:
            if title not in suggestions:
                suggestions.append(title)
            if len(suggestions) == 10:
                break

        return Response({"suggestions": suggestions})
