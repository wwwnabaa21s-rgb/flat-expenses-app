import streamlit as st
from supabase import create_client
import pandas as pd

# 1. الاتصال بقاعدة البيانات
URL = "https://ypcomffziwcxuypjarjt.supabase.co"
KEY = "sb_publishable_2i4o2roqeQfAHf0fnkDetg_Jzb9rhDD"
supabase = create_client(URL, KEY)

st.set_page_config(page_title="نظام المصاريف المشترك", layout="wide", page_icon="🏠")

# --- إدارة الجلسة ---
if 'user' not in st.session_state:
    st.session_state.user = None

# ==========================================
# 1. واجهة الدخول والتسجيل (خارج النظام)
# ==========================================
if not st.session_state.user:
    st.title("🏠 نظام إدارة السكن والمصاريف")
    tab1, tab2 = st.tabs(["🔐 تسجيل دخول", "🆕 حساب جديد"])
    
    # --- تسجيل الدخول ---
    with tab1:
        with st.form("login_form"):
            u = st.text_input("اسم المستخدم")
            p = st.text_input("كلمة المرور", type="password")
            submitted = st.form_submit_button("دخول")
            if submitted:
                res = supabase.table("users").select("*").eq("username", u).eq("password", p).execute()
                if res.data:
                    st.session_state.user = res.data[0]
                    st.success("تم الدخول!")
                    st.rerun()
                else:
                    st.error("بيانات خطأ!")

    # --- إنشاء حساب جديد ---
    with tab2:
        with st.form("signup_form", clear_on_submit=True): # يمسح البيانات بعد الانشاء
            new_u = st.text_input("اسم المستخدم الجديد")
            new_p = st.text_input("كلمة المرور الجديدة", type="password")
            if st.form_submit_button("إنشاء الحساب"):
                if new_u and new_p:
                    try:
                        data = supabase.table("users").insert({"username": new_u, "password": new_p}).execute()
                        user_id = data.data[0]['id']
                        # إضافة صاحب الحساب كأول شخص (أدمن)
                        supabase.table("roommates").insert({"account_id": user_id, "name": new_u, "is_admin": True}).execute()
                        st.success("تم الإنشاء بنجاح! يمكنك الدخول الآن.")
                    except:
                        st.error("اسم المستخدم محجوز، جرب اسماً آخر.")
                else:
                    st.warning("يرجى ملء كافة الحقول!")
    st.stop()

# ==========================================
# 2. النظام الداخلي (بعد الدخول)
# ==========================================
account = st.session_state.user
acc_id = account['id']

# --- القائمة الجانبية: إدارة الأشخاص ---
with st.sidebar:
    st.subheader(f"🏠 شقة: {account['username']}")
    if st.button("تسجيل خروج"):
        st.session_state.user = None
        st.rerun()
    
    st.divider()
    
    # إضافة زميل جديد
    st.write("➕ **إضافة شخص للسكن**")
    with st.form("add_roommate", clear_on_submit=True):
        new_name = st.text_input("الاسم")
        if st.form_submit_button("إضافة"):
            if new_name:
                try:
                    supabase.table("roommates").insert({"account_id": acc_id, "name": new_name}).execute()
                    st.success("تمت الإضافة!")
                    st.rerun()
                except:
                    st.warning("الاسم موجود مسبقاً!")
            else:
                st.warning("اكتب الاسم أولاً.")

    # عرض القائمة وحذف الأشخاص
    st.divider()
    st.write("👥 **قائمة السكان**")
    roommates_res = supabase.table("roommates").select("*").eq("account_id", acc_id).execute()
    roommates_df = pd.DataFrame(roommates_res.data)
    
    # تحضير قائمة الأسماء لاستخدامها لاحقاً (حل مشكلة NameError)
    roommate_names = roommates_df['name'].tolist() if not roommates_df.empty else []

    if not roommates_df.empty:
        for index, row in roommates_df.iterrows():
            c1, c2, c3 = st.columns([3, 1.5, 1.5])
            
            # عرض الاسم والرتبة
            role_icon = "👑" if row['is_admin'] else "👤"
            c1.write(f"{role_icon} {row['name']}")
            
            # زر الترقية
            btn_txt = "⬇️" if row['is_admin'] else "⬆️"
            if c2.button(btn_txt, key=f"role_{row['id']}", help="تغيير الصلاحية"):
                supabase.table("roommates").update({"is_admin": not row['is_admin']}).eq("id", row['id']).execute()
                st.rerun()
            
            # زر الحذف (جديد)
            if c3.button("❌", key=f"del_{row['id']}", help="حذف من السكن"):
                supabase.table("roommates").delete().eq("id", row['id']).execute()
                st.rerun()

# --- الشاشة الرئيسية: المصاريف ---
st.title("💰 المصاريف والديون")

# 1. نموذج الإضافة المحمي
with st.container():
    with st.form("add_exp_form", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        desc = c1.text_input("وصف المادة (مثلاً: عشاء)")
        # format="%d" يزيل الكسور، value=0 يبدأ من الصفر
        amount = c2.number_input("المبلغ", min_value=0, step=250, format="%d") 
        # الاختيار فقط من القائمة الموجودة
        payer = c3.selectbox("من دفع؟", roommate_names) if roommate_names else c3.warning("أضف أشخاصاً أولاً")
        
        submitted = st.form_submit_button("حفظ المصروف ✅")
        if submitted:
            # شرط: يجب تعبئة الوصف، والمبلغ أكبر من 0، واسم الدافع موجود
            if desc and amount > 0 and payer:
                supabase.table("expenses").insert({
                    "account_id": acc_id, 
                    "payer_name": payer, 
                    "description": desc, 
                    "amount": amount
                }).execute()
                st.success("تم الحفظ!")
                st.rerun()
            else:
                st.error("⚠️ يرجى كتابة الوصف وتحديد مبلغ أكبر من صفر.")

# جلب البيانات
expenses_res = supabase.table("expenses").select("*").eq("account_id", acc_id).execute()
df_exp = pd.DataFrame(expenses_res.data)

if not df_exp.empty and roommate_names:
    st.divider()
    
    # 2. الحسابات والديون
    total_amount = df_exp['amount'].sum()
    num_people = len(roommate_names)
    share = total_amount / num_people if num_people > 0 else 0
    
    k1, k2, k3 = st.columns(3)
    k1.metric("الإجمالي الكلي", f"{total_amount:,.0f}")
    k2.metric("عدد الأشخاص", num_people)
    k3.metric("القطة (الحصة)", f"{share:,.0f}")
    
    st.subheader("⚖️ التسوية (من يطلب ممن)")
    
    # عرض بطاقات الأشخاص
    # إصلاح الخطأ السابق: استخدام roommate_names بدلاً من roommates_names
    cols = st.columns(3) 
    for idx, person in enumerate(roommate_names):
        paid = df_exp[df_exp['payer_name'] == person]['amount'].sum()
        balance = paid - share
        
        status_color = "green" if balance >= 0 else "red"
        status_text = f"يطلب: {balance:,.0f}" if balance >= 0 else f"عليه دفع: {abs(balance):,.0f}"
        
        with cols[idx % 3]:
            st.info(f"👤 **{person}**\n\nمدفوعات: {paid:,.0f}\n\n**{status_text}**")

    # 3. الجداول التفصيلية (للحذف والتعديل)
    st.divider()
    st.subheader("📋 سجل المشتريات التفصيلي")
    
    for person in roommate_names:
        p_data = df_exp[df_exp['payer_name'] == person]
        if not p_data.empty:
            with st.expander(f"فاتورة: {person}"):
                # عرض البيانات
                st.dataframe(p_data[['description', 'amount', 'created_at']], use_container_width=True, hide_index=True)
                
                # حذف مادة محددة
                del_list = p_data['description'].tolist()
                c_del1, c_del2 = st.columns([3, 1])
                to_del = c_del1.selectbox("حذف مادة:", ["-- اختر --"] + del_list, key=f"s_{person}")
                
                if to_del != "-- اختر --":
                    if c_del2.button("تأكيد الحذف", key=f"b_{person}"):
                        rec_id = p_data[p_data['description'] == to_del].iloc[0]['id']
                        supabase.table("expenses").delete().eq("id", int(rec_id)).execute()
                        st.rerun()

else:
    st.info("قم بإضافة أشخاص ومصاريف لتبدأ الحسابات.")