from django.urls import path
from . import views

urlpatterns=[path("events/",views.events,name="events"),
             path("events/<int:event_id>/",views.eventdetails,name="event_details"),
             path("events/addtocart/",views.addtocart,name="add_to_cart"),
             path("events/createevent/",views.Addevent,name="createevent"),
             path("cart/",views.Cart,name="cart"),
             path("cart/checkout/",views.Checkout,name="checkout"),
             path("cart/remove/<int:item_id>/",views.delete_cartitems,name="delete_cartitem"),
             path("payment/<int:order_id>/",views.payment_page,name="payment_page"),
             path("initiate_payment/<int:order_id>/",views.initiate_payment,name="initiate_payment"),
             path("mpesa/callback/",views.mpesa_callback,name="mpesa_callback"),
             path("checkout/",views.checkout,name="checkout"),]
