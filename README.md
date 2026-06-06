# LMS Pro - API Hujjatlari (Frontend Dasturchilar uchun)

Ushbu hujjat loyihadagi barcha API endpointlari, ularning maydonlari (fields), ruxsatlari (permissions) va ishlash logikasi haqida to'liq ma'lumot beradi.

---

## 1. Tizimdagi Rollar (User Roles)
Foydalanuvchilar quyidagi 5 ta roldan biriga ega bo'ladilar:
* **`1` - Superadmin:** Tizimning to'liq egasi. Hamma narsani boshqara oladi.
* **`2` - Admin:** Filial ma'muri. O'ziga biriktirilgan filialdagi guruhlar, talabalar va oyliklarni ko'ra oladi.
* **`3` - Accountant (Buxgalter):** Buxgalteriya ishlarini olib boradi va xodimlar maoshini boshqaradi.
* **`4` - Teacher (Ustoz):** O'zining guruhlariga dars o'tadi, vazifa yuklaydi va baholaydi.
* **`5` - Student (Talaba):** Tizimda o'z baholari, dars videolari, kutubxona va vazifalarni ko'radi.

---

## 2. Autentifikatsiya (Authentication API)
Barcha so'rovlar uchun JWT Token ishlatiladi. Login amalga oshirilgandan keyin qaytgan `access_token` so'rovlar sarlavhasida (Headers) `Authorization: Bearer <access_token>` ko'rinishida yuborilishi kerak.

### 2.1. Tizimga kirish (Login)
* **Endpoint:** `POST /api/v1/auth/login/`
* **Maqsad:** Foydalanuvchini autentifikatsiya qilish.
* **Request Body:**
  ```json
  {
    "email": "user@example.com", // string (required)
    "password": "yourpassword"   // string (required)
  }
  ```
* **Response (200 OK):**
  ```json
  {
    "refresh_token": "eyJhbGciOi...",
    "access_token": "eyJhbGciOi..." // Token ichida "role" maydoni ham qaytadi.
  }
  ```

### 2.2. Tizimdan chiqish (Logout)
* **Endpoint:** `POST /api/v1/auth/logout/`
* **Maqsad:** Refresh tokenni faolsizlantirish (blacklistga qo'shish).
* **Request Body:**
  ```json
  {
    "refresh": "refresh_token_here" // string (required)
  }
  ```
* **Response (200 OK):**
  ```json
  {
    "message": "Logged out successfully"
  }
  ```

### 2.3. Parolni o'zgartirish (Change Password)
* **Endpoint:** `POST /api/v1/auth/change-password/`
* **Maqsad:** Har bir foydalanuvchi o'zining parolini yangilashi uchun.
* **Headers:** `Authorization: Bearer <access_token>`
* **Request Body:**
  ```json
  {
    "old_password": "current_password", // string (required)
    "new_password": "new_secure_password" // string (required)
  }
  ```
* **Response (200 OK):**
  ```json
  {
    "message": "Password updated successfully"
  }
  ```

### 2.4. Foydalanuvchi parolini qayta tiklash (Admin/Superadmin uchun)
* **Endpoint:** `POST /api/v1/auth/admin-reset-password/`
* **Maqsad:** Admin yoki Superadmin tomonidan biror xodim yoki talabaning parolini yangilash.
* **Headers:** `Authorization: Bearer <access_token>` (Faqat Superadmin va Admin)
* **Request Body:**
  ```json
  {
    "user_id": 4, // integer (required) - foydalanuvchining ID raqami
    "new_password": "new_password_here" // string (required)
  }
  ```
* **Response (200 OK):**
  ```json
  {
    "message": "User password reset successfully"
  }
  ```

---

## 3. Asosiy Modullar API (CRUD Operations)

### 3.1. Filiallar (Branches)
* **Endpoints:** 
  * `GET /api/v1/core/branches/` - Filiallar ro'yxati
  * `POST /api/v1/core/branches/` - Yangi filial yaratish
  * `GET /api/v1/core/branches/{id}/` - Bitta filial tafsiloti
  * `PUT/PATCH /api/v1/core/branches/{id}/` - Filialni tahrirlash
  * `DELETE /api/v1/core/branches/{id}/` - Filialni o'chirish
* **Ruxsat (Permissions):** Faqat Superadmin.
* **Fields:**
  * `id`: integer (read-only)
  * `name`: string (required) - Filial nomi (masalan: "Chilonzor filiali")
  * `address`: string (required) - Filial manzili
  * `phone`: string (required) - Filial telefon raqami

### 3.2. Xodimlar (Staffs)
* **Endpoints:**
  * `GET /api/v1/core/staffs/` - Xodimlar ro'yxati
  * `POST /api/v1/core/staffs/` - Yangi xodim (Admin, Accountant yoki Teacher) qo'shish
  * `GET /api/v1/core/staffs/{id}/` - Xodim tafsilotlari
  * `PUT/PATCH /api/v1/core/staffs/{id}/` - Xodim ma'lumotlarini tahrirlash
  * `DELETE /api/v1/core/staffs/{id}/` - Xodimni o'chirish
* **Ruxsat (Permissions):** Faqat Superadmin.
* **Xodim Yaratish (POST) Request Body:**
  ```json
  {
    "first_name": "Ali", // string (required)
    "last_name": "Valiyev", // string (required)
    "email": "ali@lms.uz", // string (required, unique)
    "password": "securepassword", // string (required)
    "role": 4, // integer (required) - 2 (Admin), 3 (Accountant), 4 (Teacher)
    "branches": [1, 2], // array of integers (required) - biriktirilgan filial ID-lari
    "course": 1, // integer (optional, null=true) - Agar o'qituvchi bo'lsa, qaysi fandan dars berishi
    "salary_type": "percent", // string (optional, default='percent') - 'percent' (foizda) yoki 'fixed' (oylik fiksirlangan maosh)
    "salary_percentage": 50, // integer (optional, default=0) - O'quvchi to'lovidan olinadigan foiz
    "fixed_salary": 5000000.00 // decimal (optional, default=0.00) - Agar fixed bo'lsa, oylik fiksirlangan maosh summasi
  }
  ```
* **Response (GET / List) formatida qo'shimcha maydonlar:**
  * `course_name`: O'qituvchi dars beradigan fanning nomi.
  * `branch_names`: Biriktirilgan filiallar nomlari ro'yxati.

### 3.3. Kurslar (Courses)
* **Endpoints:** CRUD (`/api/v1/core/courses/`)
* **Ruxsat (Permissions):** Faqat Superadmin.
* **Fields:**
  * `name`: string (required) - Kurs nomi (masalan: "Python Backend")
  * `duration_month`: integer (required) - Kurs davomiyligi (oy hisobida, masalan: 6)
  * `price`: decimal (required) - Kursning bir oylik narxi (masalan: 1000000.00)
  * `syllabus_file`: file (optional) - Kurs o'quv dasturi (PDF/DOC)

### 3.4. Guruhlar (Groups)
* **Endpoints:** CRUD (`/api/v1/core/groups/`)
* **Filtrlar:** `branch` (filial ID), `course` (kurs ID) orqali guruhlarni filtrlash mumkin.
* **Ruxsat (Permissions):** Superadmin, Adminlar (faqat o'z filialidagi) va Ustozlar (faqat o'zi dars beradigan).
* **Fields:**
  * `name`: string (required) - Guruh nomi (masalan: "P-12 Guruh")
  * `branch`: integer (required) - Filial ID raqami
  * `course`: integer (required) - Kurs ID raqami
  * `teacher`: integer (required) - O'qituvchi foydalanuvchi ID raqami (role=4)
  * `start_time`: string (required) - Dars boshlanish vaqti (HH:MM:SS, masalan: "18:00:00")
  * `end_time`: string (required) - Dars tugash vaqti (HH:MM:SS, masalan: "20:00:00")
* **Response orqali qaytadigan qo'shimcha maydonlar:**
  * `students_count`: Guruhdagi talabalar soni.
  * `branch_name`, `course_name`, `teacher_name` (o'qituvchining ism-familyasi).

### 3.5. O'quvchilar (Students)
* **Endpoints:** CRUD (`/api/v1/core/students/`)
* **Ruxsat (Permissions):** Superadmin, Admin (o'z filialidagi) va Ustoz (faqat o'z guruhidagilarni ko'radi).
* **O'quvchi qo'shish (POST) Request Body:**
  ```json
  {
    "first_name": "Eldor",
    "last_name": "Karimov",
    "middle_name": "Shavkatovich",
    "email": "eldor@example.com",
    "pnfl": "12345678901234", // string (required, 14 belgidan iborat, tizimda login paroli sifatida ham ishlatiladi)
    "phone": "998991234567",
    "group": 1 // integer (required) - guruh ID-si
  }
  ```

### 3.6. O'quvchilar yo'qlamasi (Attendances)
* **Endpoints:** CRUD (`/api/v1/core/attendances/`)
* **Filtrlar:** `date` (yil-oy-kun, masalan: `2026-05-19`), `group` (guruh ID).
* **Ruxsat (Permissions):** Superadmin, Admin, Ustoz (guruh yo'qlamasini qilish uchun) va Talabaning o'zi (faqat o'zinikini ko'ra oladi).
* **Fields:**
  * `student`: integer (required) - Talaba ID raqami
  * `group`: integer (required) - Guruh ID raqami
  * `date`: string (required) - Yo'qlama qilingan sana (YYYY-MM-DD)
  * `is_present`: boolean (optional, default=false) - Talaba darsda qatnashganligi (true - kelgan, false - kelmagan/sababsiz)

---

## 4. Talaba To'lovlari (Payments)
* **Endpoints:**
  * `GET /api/v1/core/students/{id}/pay/` - O'quvchi to'lovlar tarixini ko'rish.
  * `POST /api/v1/core/students/{id}/pay/` - Talaba to'lovini amalga oshirish.
* **Ruxsat (Permissions):** Superadmin, Admin va Buxgalter.
* **To'lov amalga oshirish (POST) Request Body:**
  ```json
  {
    "amount": 1000000.00, // decimal (required) - to'lov summasi
    "status": "paid" // string (optional, default='paid') - 'paid' yoki 'unpaid'
  }
  ```
* **Response (201 Created):**
  ```json
  {
    "id": 5,
    "student": 2,
    "amount": "1000000.00",
    "debt": "0.00", // Tizim avtomat ravishda umumiy qarzdorlikni (debt) hisoblab qo'yadi.
    "status": "paid",
    "paid_at": "2026-05-19T18:21:00Z",
    "student_name": "Eldor Karimov"
  }
  ```

---

## 5. Dars Jarayoni (Vazifalar, Videolar, Imtihonlar)

### 5.1. Ustozlar interfeysi (Teacher Panel)
* **Uy vazifasi berish:** CRUD `/api/v1/core/teacher/homeworks/`
  * *Fields:* `group` (guruh ID), `title` (vazifa nomi), `description` (tavsif), `file` (vazifa fayli), `deadline` (topshirish oxirgi muddati - DateTime).
* **Talabalar topshirgan vazifalarni ko'rish va baholash:** CRUD `/api/v1/core/teacher/submissions/`
  * *Fields:* `score` (baho/ball), `teacher_comment` (izoh).
* **Imtihon yaratish:** CRUD `/api/v1/core/teacher/exams/`
  * *Fields:* `group`, `title`, `description`, `file`, `deadline`, `max_score` (maksimal ball).
* **Dars videosini yuklash:** CRUD `/api/v1/core/teacher/videos/`
  * *Fields:* `group`, `title`, `description`, `video_file`, `video_url` (Youtube yoki boshqa havola).

### 5.2. Talabalar interfeysi (Student Panel)
Ushbu endpointlar talaba roliga moslab yozilgan bo'lib, talaba faqat o'ziga tegishli ma'lumotlarni ko'radi (Read-Only).
* **Vazifalarni ko'rish:** `GET /api/v1/core/student/homeworks/`
* **Uy vazifasini yuborish (Topshirish):** 
  * `POST /api/v1/core/student/homeworks/{id}/submit/`
  * Request Body: `file` (vazifa fayli), `description` (ixtiyoriy matn).
* **Topshirgan vazifalari va baholarini ko'rish:** `GET /api/v1/core/student/submissions/`
* **Imtihonlarni ko'rish:** `GET /api/v1/core/student/exams/`
* **Imtihon topshirish (Natijani yuborish):** 
  * `POST /api/v1/core/student/exams/{id}/submit-result/`
  * Request Body: `file` (imtihon yechilgan fayli)
* **Imtihon natijalari va baholarini ko'rish:** `GET /api/v1/core/student/exam-results/`
* **Dars videolarini ko'rish:** `GET /api/v1/core/student/videos/`
* **Talaba profili (Mening profilim):** `GET /api/v1/core/student/profile/`

---

## 6. Kutubxona va Yangiliklar (General Views)
* **Yangiliklar:** CRUD `/api/v1/core/news/` (Read-only hamma uchun, Yaratish/Tahrirlash faqat Admin/Superadmin).
  * *Fields:* `title`, `description`, `image`, `created_at`.
* **Kutubxona:** CRUD `/api/v1/core/library/` (Faqat kursga oid PDF kitoblarni saqlaydi).
  * *Fields:* `title`, `course` (kurs ID), `pdf_file`.

---

## 7. Buxgalteriya va Oylik maoshlar (Accountant / Salary API)
Ushbu endpoint o'qituvchilar va ma'muriy xodimlar (Admin, Accountant) oyligini hisoblash va nazorat qilish uchun mo'ljallangan.
* **Ruxsat (Permissions):** Superadmin va Accountant (Buxgalter).
* **Endpointlar guruhi:** `/api/v1/core/accountant/salaries/`

### 7.1. Oyliklarni hisoblash (Dinamik hisob-kitobni ko'rish)
* **Endpoint:** `POST /api/v1/core/accountant/salaries/calculate/`
* **Maqsad:** Tanlangan yil va oy uchun maoshlar qancha bo'lishini hisoblab berish (bazaga saqlamaydi, faqat hisoblab qaytaradi).
* **Request Body:**
  ```json
  {
    "year": 2026,
    "month": 5
  }
  ```
* **Response (200 OK):**
  Qaytadigan ma'lumotlar tarkibida har bir xodim bo'yicha hisob-kitob bo'ladi:
  ```json
  [
    {
      "staff_id": 3,
      "staff_name": "Ali Valiyev",
      "salary_type": "percent", // 'percent' yoki 'fixed'
      "salary_percentage": 50,
      "fixed_salary": 0.0,
      "total_students": 12,
      "total_payments": 12000000.0,
      "calculated_salary": 6000000.0, // 50% foizi
      "breakdowns": [ // Agar foizli bo'lsa, har bir o'quvchi bo'yicha batafsil ma'lumot
        {
          "student_id": 2,
          "student_name": "Eldor Karimov",
          "absences": 2, // Qoldirgan darslari
          "payments_amount": 1000000.0, // Faol to'lov summasi
          "salary_share": 500000.0, // Ustoz ulushi
          "status": "counted" // 'counted' (hisoblandi) yoki 'rolled_over' (keyingi oyga o'tdi)
        }
      ]
    },
    {
      "staff_id": 5,
      "staff_name": "Lola Sobirova",
      "salary_type": "fixed",
      "salary_percentage": 0,
      "fixed_salary": 4500000.0,
      "total_students": 0,
      "total_payments": 0.0,
      "calculated_salary": 4500000.0,
      "breakdowns": []
    }
  ]
  ```

#### 💡 Maoshni hisoblash qoidalari (Muhim logikalar):
1. **Dars qoldirish qoidasi:** Agar talaba bir oyda **4 va undan ortiq** dars qoldirgan bo'lsa (`absences >= 4`), uning to'lagan summasi keyingi oyga ko'chiriladi (`status = rolled_over`). Bu oy o'qituvchining maoshiga foiz qo'shilmaydi (keyingi oyda hisoblanadi). Agar 4 tadan kam qoldirsa, to'lov shu oyning o'zida hisobga olinadi.
2. **Kech to'lov qoidasi:** Agar o'quvchi to'lovni kechiktirib keyingi oyda to'lasa, u to'lagan oyning hisob-kitoblariga kiradi.
3. **Fiksirlangan maoshlar:** Fiksirlangan oylik oladigan xodimlar (masalan: Adminlar yoki fiks oylikdagi ustozlar) uchun oylik shunchaki belgilangan sobit oylik summasiga teng bo'ladi.

### 7.2. Hisobotni tasdiqlash va saqlash (Save Report)
* **Endpoint:** `POST /api/v1/core/accountant/salaries/save-report/`
* **Maqsad:** Hisoblangan oyliklarni va o'quvchilar bo'yicha to'liq statistikani ma'lumotlar bazasida (hisobot sifatida) saqlab qo'yish.
* **Request Body:**
  ```json
  {
    "year": 2026,
    "month": 5
  }
  ```
* **Response (201 Created):** Saqlangan oyliklar ro'yxati (serializatsiya qilingan formatda).

### 7.3. Oylik to'langanligini tasdiqlash (Pay Salary)
* **Endpoint:** `POST /api/v1/core/accountant/salaries/{id}/pay/`
* **Maqsad:** Maosh berilganidan keyin uning holatini `pending` (kutilmoqda) dan `paid` (to'landi) holatiga o'tkazish.
* **Response (200 OK):** Yangilangan oylik maosh obyekti.

---

## 8. Avtomatik Bildirishnomalar (Notifications API)
Ushbu bo'lim dars soatlari o'zgarganda yoki dars qoldirilganda/o'tib berilganda guruh talabalari uchun avtomatik hosil bo'ladigan bildirishnomalarni olish uchun mo'ljallangan.

* **Endpoint:** `GET /api/v1/core/notifications/`
* **Ruxsat (Permissions):** Autentifikatsiyadan o'tgan barcha foydalanuvchilar (Teacher, Student, Admin).
* **Filtrlash:** Guruh bo'yicha olish uchun `group` parametridan foydalaniladi.
  * URL misol: `GET /api/v1/core/notifications/?group=1`
* **Response (200 OK):**
  ```json
  [
    {
      "id": 1,
      "group": 1,
      "title": "Dars holati o'zgardi: Ko'chirilgan",
      "message": "Dars 2026-05-25 sanasidan 2026-05-26 sanasiga ko'chirildi (Bayram munosabati bilan).",
      "created_at": "2026-05-19T22:45:00Z"
    },
    {
      "id": 2,
      "group": 1,
      "title": "Dars soati vaqti o'zgardi",
      "message": "Dars soati yangilandi. Yangi vaqt: 09:00 - 11:00 (eski vaqt: 18:00 - 20:00)",
      "created_at": "2026-05-19T22:42:00Z"
    }
  ]
  ```

#### 💡 Bildirishnomalar hosil bo'lish qoidalari (Avtomatik backend logikasi):
1. **Dars ko'chirilganda/qoldirilganda:** Admin yoki o'qituvchi tomonidan `LessonReschedule` (Dars ko'chirish) jadvaliga yangi ma'lumot qo'shilganda yoki uning holati (status) o'zgarganda avtomatik ravishda bildirishnoma yaratiladi.
2. **Dars soati o'zgarganda:** Guruhning (`Group`) dars boshlanish (`start_time`) yoki tugash (`end_time`) vaqtlariga o'zgartirish kiritilganda, tizim avtomat ravishda eski va yangi dars vaqtlari haqida bildirishnoma yaratadi.

---

## 9. Qoldirilgan/Ko'chirilgan Darslar (Lesson Reschedules API)
Ushbu endpoint qoldirilgan yoki ko'chirilgan darslarni boshqarish uchun xizmat qiladi.

* **Endpoints:** CRUD (`/api/v1/core/reschedules/`)
* **Ruxsat (Permissions):** Tizimga kirgan barcha foydalanuvchilar (`IsAuthenticated`).
* **Fields:**
  * `id`: integer (read-only)
  * `group`: integer (required) - guruh ID-si
  * `reason`: string (required) - sababi
  * `original_date`: string (required) - darsning asl sanasi (YYYY-MM-DD)
  * `new_date`: string (optional, null=true) - darsning yangi sanasi (YYYY-MM-DD)
  * `status`: string (required) - `missed` (Qoldirilgan), `moved` (Ko'chirilgan), `done` (O'tib berilgan)
* **Qo'shimcha response maydonlari (read-only):**
  * `group_name`: Guruh nomi.
  * `teacher_name`: O'qituvchi ism-familiyasi.
  * `branch_id`: Guruh biriktirilgan filial ID-si.

---

## 10. Talabaning To'lovlar Tarixi (Get Student Payments)
* **Endpoint:** `GET /api/v1/core/students/{student_id}/pay/`
* **Maqsad:** Muayyan talabaning barcha to'lovlar tarixini olish.
* **Ruxsat (Permissions):** Superadmin, Admin va Buxgalter.
* **Response (200 OK):**
  ```json
  [
    {
      "id": 1,
      "student": 2,
      "amount": "1000000.00",
      "debt": "0.00",
      "status": "paid",
      "paid_at": "2026-05-19T18:21:00Z",
      "student_name": "Eldor Karimov"
    }
  ]
  ```
