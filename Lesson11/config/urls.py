from django.contrib import admin
from django.urls import path, include
from django.views.generic import RedirectView

urlpatterns = [
    path('', RedirectView.as_view(pattern_name='tours:tour_list', permanent=False)),
    path('admin/doc/', include('django.contrib.admindocs.urls')),
    path('admin/', admin.site.urls),
    path('accounts/', include('accounts.urls')),
    path('captcha/', include('captcha.urls')),
    path('blog/', include('blog.urls')),
    path('crud/', include('crud.urls')),
    path('tours/', include('tours.urls')),
    path('api/', include('api.urls')),
]

handler404 = 'api.handlers.json_not_found'
handler500 = 'api.handlers.json_server_error'
