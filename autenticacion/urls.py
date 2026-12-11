from django.urls import path
from .views import LoginView, LogoutView, TiendaListView, TiendaToggleActivaView
from .views_tenderos import (
    TenderoListCreateView, TenderoToggleView, TenderoClaveView,
)
urlpatterns = [
    path('login/', LoginView.as_view(), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('tiendas/', TiendaListView.as_view(), name='tiendas-list'),
    path('tiendas/<int:pk>/toggle/', TiendaToggleActivaView.as_view(), name='tiendas-toggle'),
    path('tenderos/',                     TenderoListCreateView.as_view()),
    path('tenderos/<int:pk>/toggle/',     TenderoToggleView.as_view()),
    path('tenderos/<int:pk>/clave/',      TenderoClaveView.as_view()),
]