from django.shortcuts import render,get_object_or_404,redirect
from .models import Event,TicketTypes,Cartitems,OrderItem,Orders,Payment,Ticket
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.db import transaction
from decimal import Decimal
import re
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from .mpesa import stk_push_request
import logging
from django.db.models import F

logger = logging.getLogger(__name__)

def events(request):
    try:
     events=Event.objects.all()
    

     return render(
        request,
        "dashboard.html",
        {"events":events}
     )
    except Exception as e:
       messages.error(request,e)

def eventdetails(request, event_id):
   
      event=get_object_or_404(Event,id=event_id)
      
      return render(
         request,
         "eventdetails.html",
         {"event":event}
      )
   
@login_required
@require_POST
def addtocart(request):
   try:
      tickettypeid=int(request.POST.get("tickettype"))
      quantity=int(request.POST.get("quantity",1))
   except(TypeError,ValueError):
      messages.error(request,"Enter a valid quantity and tickettype")
      return redirect("events")
   if quantity < 1 :
      messages.error(request,"Quantity should be atleast 1")
      return redirect("events")
   if not tickettypeid:
      messages.error(request,"please select one tickettype")
      return redirect("events")
      
   with transaction.atomic():
      ticketype=get_object_or_404(TicketTypes.objects.select_for_update(),id=tickettypeid)
      cartitem=Cartitems.objects.filter(user=request.user,ticketype=ticketype).first()
      already_in_cart=(cartitem.quantity if cartitem else 0)

      if already_in_cart + quantity > ticketype.quantity:
         messages.error(request,"not enough tickets")
         return redirect("event_details",event_id=ticketype.event.id)

      if cartitem:
         cartitem.quantity += quantity
         cartitem.save(update_fields=["quantity"])
      else:
         Cartitems.objects.create(
            user=request.user,
            ticketype=ticketype,
            quantity=quantity
         )
   messages.success(request,"Tickets added to your cart")
   return redirect("cart")

@login_required
def Cart(request):
   cart_items=Cartitems.objects.filter(
      user=request.user ).select_related("ticketype")
   total=sum(item.totalprice() for item in cart_items)
   context={"cartitems":cart_items,"total":total,}

   return render(request,"cart.html",context)

@login_required
@require_POST
def delete_cartitems(request,item_id):
   
   cart_item=get_object_or_404(Cartitems,user=request.user,id=item_id)
   cart_item.delete()
   return redirect("cart")


@login_required
def payment_page(request,order_id):
   order=get_object_or_404(
      Orders,
      id=order_id,
      buyer=request.user
   )
   if order.status !="pending":
        messages.error(request, "This order cannot be paid.")
        return redirect("cart")
   return render(
      request,"payment.html",{"order":order}
   )
@login_required
@require_POST

def checkout(request):
   try:
      with transaction.atomic():
          
              # Retrieve the logged-in user's cart items.
            cart_items = list(
                Cartitems.objects.filter(
                    user=request.user
                ).select_related("ticketype")
            )

            # Check whether the cart is empty.
            if not cart_items:
                messages.error(request, "Your cart is empty.")
                return redirect("cart")

            total_amount = Decimal("0.00")

            # Calculate the total and validate quantities.
            for item in cart_items:

                ticket_type = item.ticketype

                if item.quantity <= 0:
                    raise ValueError("Invalid ticket quantity.")

                if item.quantity > ticket_type.quantity:
                    raise ValueError(
                        f"Not enough {ticket_type.name} tickets available."
                    )

                total_amount += (
                    ticket_type.price * item.quantity
                )

            # Create the order.
            order = Orders.objects.create(
                buyer=request.user,
                amount=total_amount,
                status="pending"
            )

            # Create an OrderItem for every cart item.
            for item in cart_items:

                OrderItem.objects.create(
                    order_id=order,
                    cart_item=item,
                    ticket_type=item.ticketype,
                    quantity=item.quantity,
                    price=item.ticketype.price
                )

        # Send the customer to the payment page.
            return redirect(
            "payment_page",
            order_id=order.id
        )
   except ValueError as error:
        messages.error(request, str(error))
        return redirect("cart")




@login_required
def Addevent(request):
   if request.method =='POST':
      name=request.POST.get("name","").strip()
      description=request.POST.get("description","").strip()
      location=request.POST.get("location","").strip()
      date=request.POST.get("date","")
      start_time=request.POST.get("time","")
      created_by=request.user

      ticket_names=request.POST.getlist("ticket_name[]")
      prices=request.POST.getlist("price[]")
      quantities=request.POST.getlist("quantity[]")

      if not all([name,description,location,date,start_time]):
         messages.error(request,"fill in all event details")
         return render(request,"addevent.html")

      if not (len(ticket_names) == len(prices) == len (quantities)):
         messages.error(request,"fill in all the ticket details")
         return render (request,"addevent.html")

      validated_tickettyes=[]
      for ticket_name,price,quantity in zip(ticket_names,prices,quantities):
         ticket_name=ticket_name.strip()
         price=Decimal(price)
         quantity=int(quantity)

         if (price < 0 or quantity <0):
           messages.error(request,"enter valid prices and quantities for the tickets")
           return render(request,"addevent.html")
         validated_tickettyes.append({"name":ticket_name,"price":price,"quantity":quantity})
      try:
          with transaction.atomic():
            event=Event.objects.create(
               name=name,
               description=description,
               location=location,
               date=date,
               start_time=start_time,
               created_by=created_by
             )
            for tickettype in validated_tickettyes:
               TicketTypes.objects.create(
                  event=event,
                  name=tickettype["name"],
                  price=tickettype["price"],
                  quantity=tickettype["quantity"]
                    )

            messages.success(request,"Event and tickettypes created successfully")
            return redirect("dashboard")
      except:
            messages.error(request,"Failed to create the event and tickets")
            return render(request,"addevent.html")

   return render(request,"addevent.html")

def format_phonenumber(phone):
   phone=re.sub(r"\D","", phone)
   if phone.startswith("0"):
      phone="254 + phone[1:]"
   elif phone.startswith("7"):
      phone="254 + phone"
   
   if not re.fullmatch(r"254[17]\d{8}", phone):
        raise ValueError("Enter a valid Kenyan M-Pesa phone number.")

   return phone
@login_required
@require_POST
def initiate_payment(request,order_id):
   order = get_object_or_404(
        Orders,
        id=order_id,
        buyer=request.user
    )

   if order.status != "pending":
        messages.error(request, "This order cannot be paid.")
        return redirect("cart")
   try:
      phonenumber=format_phonenumber(request.POST.get("phonenumber",""))
      amount=Decimal(order.amount)
      if amount <= 0 or amount != amount.to_integral_value():
            raise ValueError(
                "The order amount must be a positive whole number of KSh."
            )
      payment = Payment.objects.create(
            order=order,
            phone_number=phonenumber,
            amount=amount,
            status="pending"
        )
      response = stk_push_request(
            phone_number=phonenumber,
            amount=int(amount),
            order_id=order.id
        )
      if response.get("ResponseCode") !="0":
         payment.status="failed"
         payment.save()

         messages.error(
            request,"Safaricom could not initiate payment, try again"
         )
         return redirect("payment_page",order_id=order.id)
      
      payment.checkout_request_id=response.get("CheckoutRequestID")
      payment.merchant_request_id=response.get("MerchantRequestID")
      payment.save()

      messages.success(
            request,
            "Payment request sent. Check your phone and complete the M-Pesa prompt."
        )
      
      return redirect("payment.html",{"order":order})
   except ValueError as error:
        messages.error(request, str(error))
        return redirect("payment_page",order_id=order.id)

   except Exception:
        messages.error(
            request,
            "We could not start the payment. Please try again later."
        )

        return redirect("payment_page",order_id=order.id)

   @csrf_exempt
   @require_POST
   def mpesa_callback(request):
      try:
         import json
         data= json.loads(request.body)
         callback=data["Body"]["stkCallback"]
         checkout_requestid=callback["CheckoutRequestID"]
         result_code=callback["ResultCode"]

         with transaction.atomic():
            payment=Payment.objects.select_for_update().get(
               checkout_request_id=checkout_requestid
            )
            # prevent a repeated callback from processing payment again
            if payment.status=="successful":
               return JsonResponse({"ResultCode": 0, "ResultDesc": "Already processed"})
            if (result_code!=0):
               payment.status="failed"
               payment.save()
               return JsonResponse({"ResultCode": 0, "ResultDesc": "payment failure recorded"})

            metadata=callback["CallbackMetadata"]["Item"]
            details={item["Name"]:item.get("Value")
                     for item in metadata}
            receipt=details.get("MpesaReceiptNumber")
            paid_amount=details.get("Amount")
            phone=details.get("PhoneNumber")

            if(
               not receipt
               or paid_amount is None
               or phone is None
               or Decimal(str(paid_amount))!=payment.amount
               or format_phonenumber(str(phone))!=payment.phone_number
            ):
               payment.status="failed"
               payment.save()

               return JsonResponse({
                    "ResultCode": 0,
                    "ResultDesc": "Payment details did not match"
                })
            payment.status="successful"
            payment.mpesa_receipt_number=str(receipt)
            payment.save()

            order=payment.order
            order.status="paid"
            
            order.save(update_fields=["status"])
            order_items=OrderItem.objects.filter(
               order_id=order.id
            ).select_related("ticket_type","cart_item","ticket_type__event")
            for order_item in order_items:
               for i in range(order_item.quantity):
                  Ticket.objects.create(
                     buyer=order.buyer,
                     event=order_item.ticket_type.event,
                     order_item=order_item,
                     price=order_item.price,
                     ticket_type=orer_item.ticket_type.name
                  )
               if order_item.cart_item:
                  order_item.cart_item.delete()
               ticket_type=order_item.ticket_type
               ticket_type.quantity=F("quantity") - order_item.quantity
               ticket_type.save(update_fields=["quantity"])


            return JsonResponse({
            "ResultCode": 0,
            "ResultDesc": "Payment processed successfully"
        })
      
      except Exception:
        logger.exception("M-Pesa callback processing failed")
        return JsonResponse({
            "ResultCode": 0,
            "ResultDesc": "Callback received"
        })

      
            












   


   
       


# Create your views here.
