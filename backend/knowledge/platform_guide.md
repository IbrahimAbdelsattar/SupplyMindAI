# overview | What SupplyMind AI does
SupplyMind AI helps a company decide what to stock and when to reorder. It forecasts monthly demand for each product from past sales, compares the forecast with stock on hand, and suggests how much to order. The pages are Dashboard, Forecasting, Inventory, Materials (BOM), Purchase Orders, AI Insights, Reports, Alerts, MLOps, User Management and Settings. The menu shows only the pages your role can open.
---ar
سبلاي مايند منصة بتساعد الشركة تقرر تخزّن إيه وتعيد الطلب إمتى. بتتوقع الطلب الشهري لكل منتج من المبيعات السابقة، وتقارنه بالمخزون الموجود، وتقترح كمية الطلب. الصفحات: لوحة القيادة، التوقعات، المخزون، قائمة المواد، أوامر الشراء، الرؤى الذكية، التقارير، التنبيهات، مراقبة النماذج، المستخدمين، الإعدادات. القائمة بتعرض الصفحات المسموحة لدورك بس.

# roles | Roles and permissions: who can open which page
There are four roles. A Viewer can open Dashboard, Inventory, AI Insights, Alerts and Settings, and can read but not change data. An Analyst can also open Forecasting and Materials (BOM), generate AI insights and use the assistants. A Manager can also change stock, create purchase orders and generate reports. An Admin can do everything, including MLOps and User Management. If a page is missing from your menu or says you are not authorized, ask an administrator to change your role.
---ar
في أربع أدوار (صلاحيات). المشاهد (Viewer) يفتح لوحة القيادة والمخزون والرؤى الذكية والتنبيهات والإعدادات، ويقرأ من غير تعديل. المحلل (Analyst) يفتح كمان التوقعات وقائمة المواد، ويولّد الرؤى ويستخدم المساعد. مدير القسم (Manager) يعدّل المخزون ويعمل أوامر شراء وتقارير. مدير النظام (Admin) يعمل كل حاجة، ومنها مراقبة النماذج وإدارة المستخدمين. لو صفحة مش ظاهرة عندك أو مش مسموح بيها، اطلب من مدير النظام يغيّر دورك.

# account | Accounts, sign-in and passwords
There is no public sign-up. An administrator creates each account on the User Management page and gives you a temporary password, which you must change the first time you sign in. If you forget your password or cannot sign in, ask an administrator to reset it: you get a new temporary password and every open session is signed out.
---ar
مفيش تسجيل حساب عام. مدير النظام بيعمل الحساب من صفحة إدارة المستخدمين ويديك كلمة مرور مؤقتة لازم تغيّرها أول مرة تدخل. لو نسيت كلمة المرور (الباسورد) أو مش عارف تسجل دخول، اطلب من مدير النظام يعمل إعادة تعيين: هتاخد كلمة مرور مؤقتة جديدة وكل الجلسات المفتوحة هتتقفل.

# dashboard | Dashboard (Command Center)
The Dashboard is the starting page. It shows a daily brief, critical alerts, recommended actions, business health, financial impact and quick actions. Quick actions can refresh the inventory snapshot, generate reports, run the forecast or retrain the model, depending on your role. Click Take Action on a recommendation to go to the page where you can act on it.
---ar
لوحة القيادة هي صفحة البداية. فيها ملخص اليوم، والتنبيهات الحرجة، والإجراءات المقترحة، وصحة الأعمال، والأثر المالي، والإجراءات السريعة. الإجراءات السريعة بتحدّث لقطة المخزون أو تولّد التقارير أو تشغّل التوقع أو تعيد تدريب النموذج حسب دورك.

# forecasting | Forecasting page: how to see a demand forecast
Open Forecasting, choose a product and a horizon of 1, 3 or 6 months. The chart shows recorded sales and the forecast with its likely range, which is the range that held 8 out of 10 past months. The table lists predicted demand per month, and Export CSV downloads it. Generate AI Analysis writes a summary with risks and recommendations. You need the Analyst role or higher.
---ar
عشان تشوف توقعات الطلب افتح صفحة التوقعات، واختار المنتج والمدة: شهر أو 3 أو 6 شهور. الرسم بيعرض المبيعات المسجلة والتوقع والنطاق المرجّح. الجدول فيه الطلب المتوقع لكل شهر، وزر تصدير CSV بينزّله. زر إنشاء تحليل بيكتب ملخص بالمخاطر والتوصيات. محتاج دور محلل أو أعلى.

# forecast-accuracy | What forecast accuracy means
Forecast Accuracy is measured, not guessed: the system forecasts past months using only the months before them and compares the result with what was really sold. An accuracy of 80% means the forecasts were off by about 20% of the units sold. The MLOps page also compares it with simply repeating last month's sales. If sales data is old, the page warns you, because a forecast far past the last recorded sale is less useful.
---ar
دقة التوقع مقاسة مش مخمّنة: النظام بيتوقع شهور قديمة من اللي قبلها بس ويقارن بالمبيعات الفعلية. دقة 80% معناها إن الفرق حوالي 20% من الوحدات المباعة. لو بيانات المبيعات قديمة الصفحة بتنبهك لأن التوقع البعيد عن آخر بيع أقل فايدة.

# inventory | Inventory page: checking stock and reordering
Inventory lists every finished product with its stock level, average daily demand, days of coverage and status. The recommendations show the reorder point, safety stock and suggested order quantity. Managers can apply a change or create a purchase order from a product. The Raw materials tab shows component stock. To ask questions about real stock numbers, use Ask Stock Mind on this page: click a row first to focus on one product.
---ar
صفحة المخزون بتعرض كل منتج نهائي ومستوى المخزون والطلب اليومي وأيام التغطية والحالة. التوصيات فيها نقطة إعادة الطلب ومخزون الأمان والكمية المقترحة. مدير القسم يقدر يطبّق التغيير أو يعمل أمر شراء من المنتج. تبويب المواد الخام بيعرض مخزون المكونات. لو عايز تسأل عن أرقام المخزون الحقيقية استخدم "اسأل ستوك مايند" في نفس الصفحة واختار صف المنتج الأول.

# concepts | Safety stock, reorder point, EOQ, coverage and lead time
Lead time is how many days a supplier needs to deliver. Safety stock is extra stock kept for days when demand is higher than usual. The reorder point is the stock level at which you should order: expected demand during the lead time plus safety stock. EOQ, the economic order quantity, is the order size that balances ordering cost with the cost of holding stock. Coverage, or days of supply, is how long current stock lasts at the current rate of sales. Under 5 days is low; over 90 days is overstock.
---ar
مدة التوريد (lead time) هي عدد الأيام اللي المورد محتاجها يسلّم. مخزون الأمان (safety stock) كمية زيادة للأيام اللي الطلب فيها أعلى من المعتاد. نقطة إعادة الطلب (reorder point) هي مستوى المخزون اللي لازم تطلب عنده: الطلب المتوقع خلال مدة التوريد زائد مخزون الأمان. الكمية الاقتصادية EOQ بتوازن بين تكلفة الطلب وتكلفة التخزين. التغطية هي عدد الأيام اللي المخزون الحالي يكفيها: أقل من 5 أيام منخفض، وأكتر من 90 يوم مخزون زائد.

# materials | Materials (BOM): planning raw materials and production
The Materials page turns a product forecast, or a number of units you want to build, into a list of raw materials. It uses the bill of materials (BOM), stock on hand and supplier quotes to show what to buy, the first shortage and the earliest completion date. Managers can import the BOM as a CSV file. If a material shows Unrecorded, record its count in Inventory under Raw materials first.
---ar
صفحة قائمة المواد بتحوّل توقع المنتج أو عدد الوحدات اللي عايز تصنّعها لقائمة مواد خام. بتستخدم قائمة المواد (BOM) والمخزون وأسعار الموردين عشان توضح تشتري إيه وأول نقص وأقرب ميعاد للانتهاء. مدير القسم يقدر يستورد القائمة كملف CSV. لو مادة مش مسجلة سجّل عددها الأول من المخزون، تبويب المواد الخام.

# purchase-orders | Purchase orders: creating, approving and receiving
Create a purchase order from a product on the Inventory page: enter the quantity and optional notes, then Create PO. It then appears on the Purchase Orders page with the status Created. A manager approves it, and marks it received when the goods arrive. Receiving an order adds its quantity to stock automatically.
---ar
عشان تعمل أمر شراء افتح المخزون واختار المنتج واكتب الكمية والملاحظات واضغط إنشاء. الأمر هيظهر في صفحة أوامر الشراء بحالة "تم الإنشاء". مدير القسم يعتمده، ولما البضاعة توصل يعلّمه "تم الاستلام"، وساعتها الكمية بتتضاف للمخزون تلقائي.

# insights | AI Insights page
AI Insights explains one product at a time. Choose a product and click Generate AI Insights: you get key findings with the figures behind them, an executive summary and recommendations. The Strategic Insights Assistant on the same page answers follow-up questions. The text is written by AI from your data, so check important decisions against the Inventory and Forecasting pages.
---ar
صفحة الرؤى الذكية بتشرح منتج واحد في كل مرة. اختار المنتج واضغط توليد الرؤى الذكية: هتاخد أهم النتائج بالأرقام اللي وراها وملخص تنفيذي وتوصيات. النص مكتوب بالذكاء الاصطناعي من بياناتك، فراجع القرارات المهمة من صفحتي المخزون والتوقعات.

# reports | Reports: generating and downloading
Open Reports and choose Generate for one report or Generate all. The reports are inventory summary, sales performance, ABC analysis, purchase analysis and operations overview. Each one can be previewed or downloaded as a CSV file that opens in Excel. ABC analysis groups products by revenue: A products bring in about 80% of it, B the next 15%, C the rest. You need the Manager role or higher.
---ar
افتح التقارير واضغط توليد لتقرير واحد أو توليد الكل. التقارير: ملخص المخزون، أداء المبيعات، تحليل ABC، تحليل المشتريات، نظرة عامة على العمليات. كل تقرير تقدر تعاينه أو تنزّله (تحميل) كملف CSV يفتح في إكسل. تحليل ABC بيقسم المنتجات حسب الإيراد: A حوالي 80%، وB الـ 15% اللي بعدها، وC الباقي. محتاج دور مدير قسم أو أعلى.

# alerts | Alerts: what they mean and what to do
The Alerts page lists products that need attention. Stockout means there is no stock left. Low stock means the remaining stock lasts less than 5 days. Acknowledge marks an alert as seen. To act on a stockout or low stock alert, create a purchase order.
---ar
صفحة التنبيهات بتعرض المنتجات اللي محتاجة انتباه. نفاد المخزون معناه مفيش كمية خالص. مخزون منخفض معناه اللي فاضل يكفي أقل من 5 أيام. "تأكيد" معناها إنك شفت التنبيه. للتصرف في نقص المخزون اعمل أمر شراء.

# mlops | MLOps page: model monitoring and retraining
MLOps is for administrators. It shows how accurate the forecast model was month by month, whether recent data differs from the year before (data drift), when the model was last trained and how busy the server is. Retrain Model trains again on current sales. The model also retrains by itself every 30 days.
---ar
صفحة مراقبة النماذج لمديري النظام. بتعرض دقة نموذج التوقع شهر بشهر، وهل البيانات الحديثة اختلفت عن السنة اللي قبلها، وآخر تدريب، وحِمل السيرفر. زر إعادة تدريب النموذج بيدرّبه على المبيعات الحالية، وهو كمان بيعيد التدريب لوحده كل 30 يوم.

# settings | Settings: language, dark mode, currency and notifications
In Settings you can switch between English and Arabic, turn dark mode on or off, choose which notifications you get, and pick the currency used to display money: USD, EUR, GBP or EGP. The language and theme buttons are also in the menu. Click Save Settings to keep the changes.
---ar
من الإعدادات تقدر تغيّر اللغة بين العربي والإنجليزي، وتشغّل الوضع الداكن (الليلي)، وتختار الإشعارات، وتحدد العملة: دولار أو يورو أو جنيه إسترليني أو جنيه مصري. زرار اللغة والوضع الليلي موجودين كمان في القائمة. اضغط حفظ الإعدادات.

# assistants | The two assistants: Copilot and Ask Stock Mind
SupplyMind Copilot, the round button at the corner of every page, explains how to use the platform. It does not see your business data. Ask Stock Mind, on the Inventory page, is connected to your data and answers questions about stock levels, reorder quantities, coverage and demand. Both answer in English or Arabic, and are available to Analysts, Managers and Admins.
---ar
في مساعدين اتنين. مساعد سبلاي مايند (الزر الدائري في ركن الصفحة) بيشرح إزاي تستخدم المنصة ومش بيشوف بيانات شغلك. "اسأل ستوك مايند" في صفحة المخزون متوصل ببياناتك وبيرد على أسئلة المخزون وكميات إعادة الطلب والتغطية والطلب. الاتنين بيردوا بالعربي والإنجليزي، ومتاحين للمحلل ومدير القسم ومدير النظام.
