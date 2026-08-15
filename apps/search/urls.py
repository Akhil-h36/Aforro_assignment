from django.urls import path
from .views import ProductSearchAPIView,ProductAutocompleteAPIView






urlpatterns=[

    path("products/", ProductSearchAPIView.as_view(), name="product-search"),
    path("suggest/", ProductAutocompleteAPIView.as_view(), name="product-suggest"),
]