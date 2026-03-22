from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import stripe
import json
import os

app = FastAPI()

# CORS — autoriser ton site GitHub Pages
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://669gxtiti-dev.github.io"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

# Clés Stripe — à mettre dans les variables d'environnement Railway
stripe.api_key = os.environ.get("STRIPE_SECRET_KEY", "")
WEBHOOK_SECRET = os.environ.get("STRIPE_WEBHOOK_SECRET", "")

# Base de données simple en mémoire (remplacer par SQLite si besoin)
purchases = {}  # {session_id: {email, product, active}}

# IDs de tes produits Stripe
PRODUCT_MAP = {
    "price_x2": "x2",       # Remplace par ton vrai price ID Stripe X2
    "price_noad": "noad",   # Remplace par ton vrai price ID Stripe NoAd
}

@app.get("/")
def root():
    return {"status": "PlinkoCash backend OK"}

@app.post("/webhook")
async def stripe_webhook(request: Request):
    """Reçoit les confirmations de paiement Stripe automatiquement"""
    payload = await request.body()
    sig_header = request.headers.get("stripe-signature")
    
    try:
        event = stripe.Webhook.construct_event(payload, sig_header, WEBHOOK_SECRET)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    if event["type"] == "checkout.session.completed":
        session = event["data"]["object"]
        session_id = session["id"]
        email = session.get("customer_details", {}).get("email", "")
        
        # Récupérer le produit acheté
        line_items = stripe.checkout.Session.list_line_items(session_id)
        product_type = "unknown"
        for item in line_items.data:
            price_id = item.price.id
            if price_id in PRODUCT_MAP:
                product_type = PRODUCT_MAP[price_id]
        
        # Sauvegarder l'achat
        purchases[session_id] = {
            "email": email,
            "product": product_type,
            "active": True
        }
        
        print(f"✅ Achat confirmé: {email} → {product_type}")
    
    return {"status": "ok"}

@app.get("/verify/{session_id}")
def verify_purchase(session_id: str):
    """Le jeu appelle cette route pour vérifier si un achat est valide"""
    if session_id in purchases:
        p = purchases[session_id]
        return {"valid": True, "product": p["product"], "email": p["email"]}
    
    # Vérifier directement chez Stripe si pas en mémoire
    try:
        session = stripe.checkout.Session.retrieve(session_id)
        if session.payment_status == "paid":
            line_items = stripe.checkout.Session.list_line_items(session_id)
            product_type = "unknown"
            for item in line_items.data:
                if item.price.id in PRODUCT_MAP:
                    product_type = PRODUCT_MAP[item.price.id]
            return {"valid": True, "product": product_type}
    except:
        pass
    
    return {"valid": False}
