from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
import mysql.connector

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# -----------------------------
# اتصال قاعدة البيانات
# -----------------------------
def get_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="",
        database="store",
        charset="utf8mb4",
        use_unicode=True
    )


# -----------------------------
# جلب بيانات المستخدم
# -----------------------------
def get_user_profile(user_id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM users WHERE user_id=%s", (user_id,))
    user = cursor.fetchone()

    conn.close()

    if not user:
        raise Exception(f"User {user_id} not found")

    return user


# -----------------------------
# جلب المنتجات + الفئة
# -----------------------------
def get_products():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    query = """
    SELECT p.product_id, p.product_name_ar, p.product_desc_ar,
           p.product_price, p.product_rating,
           c.category_name_ar, p.product_category
    FROM products p
    JOIN categories c ON p.product_category = c.category_id
    """
    cursor.execute(query)
    products = cursor.fetchall()

    conn.close()
    return products


# -----------------------------
# خوارزمية تشابه نصوص بسيطة
# -----------------------------
def text_similarity(a, b):
    if not a or not b:
        return 0
    s1 = set(a.split())
    s2 = set(b.split())
    common = s1.intersection(s2)
    return len(common) / max(len(s1), len(s2))


# -----------------------------
# بناء محتوى المستخدم
# -----------------------------
def build_user_content(user):
    return " ".join([
        str(user.get("favorite_categories", "")),
        str(user.get("favorite_styles", "")),
        str(user.get("favorite_price_range", "")),
    ])


# -----------------------------
# دالة التوصيات بدون sklearn
# -----------------------------
def recommend(user_id, top_n=5):
    user = get_user_profile(user_id)
    products = get_products()

    user_text = build_user_content(user)

    results = []

    for p in products:
        # تشابه الفئات
        category_score = 1 if str(p["product_category"]) in str(user.get("favorite_categories", "")) else 0

        # تشابه النصوص
        desc_score = text_similarity(p["product_desc_ar"], user_text)

        # فرق السعر
        try:
            price_diff = abs(float(p["product_price"]) - float(user.get("favorite_price_range", 0)))
            price_score = max(0, 1 - (price_diff / 100))
        except:
            price_score = 0

        # مجموع التشابه
        final_similarity = (category_score * 0.5) + (desc_score * 0.3) + (price_score * 0.2)

        p["similarity"] = round(final_similarity, 3)
        results.append(p)

    # ترتيب حسب التشابه
    results.sort(key=lambda x: x["similarity"], reverse=True)

    return results[:top_n]


# -----------------------------
# API Model
# -----------------------------
class RecommendRequest(BaseModel):
    user_id: int
    top_n: int = 5


# -----------------------------
# API Endpoint
# -----------------------------
@app.post("/recommend")
def get_recommendations(data: RecommendRequest):
    try:
        recs = recommend(data.user_id, data.top_n)
        return {"status": "success", "recommendations": recs}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))