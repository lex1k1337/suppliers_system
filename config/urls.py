from django.contrib import admin
from django.urls import include, path


urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('suppliers.urls')),
    path('', include('suppliers.web_urls')),
]
