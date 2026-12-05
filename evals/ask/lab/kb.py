"""X1: a pilot help set for the retrieval experiment only (not the product's knowledge base), and its questions.

Passages are in English, written for a shopkeeper, and say only what the app does from the user's side. `asks` are
shop phrasings a passage answers, kept as metadata so the experiment can test whether they help. The questions are
written separately and do not copy any `asks` line. Each meaning has one question in Roman Urdu, one in Urdu script
and one in English; ten more have no passage, where the right result is "no help on this".
"""
import json
from pathlib import Path

KB = [
    ("profit", "How profit is worked out",
     "Profit for a period is your net sales, less the cost of the goods you sold, less your paid expenses and any "
     "stock lost to damage or a short count. The cost of goods is the average cost you paid for each item, not "
     "today's price. Profit is only as right as the purchase costs and expenses you entered.",
     ["munafa kaise nikalta hai", "profit kaise calculate hota hai"]),
    ("profit_low", "Why profit can look low or negative",
     "Profit drops when expenses such as rent or wages fall in the period, when stock is written off as damaged or "
     "missing, or when purchase costs were entered higher than they were. A month where rent is paid early can show "
     "a loss even if sales are good. Open each line of the profit report to see the entries behind it.",
     ["munafa kam kyun hai", "nuqsan kyun dikha raha hai"]),
    ("average_cost", "Average cost of an item",
     "Each item keeps one average cost. When you buy more, the new units are mixed with what you had, and the "
     "average moves. When you sell, the cost taken out is that average. So the same item bought at 140 and 145 "
     "costs somewhere between them, not the latest price.",
     ["average cost kya hai", "lagat kaise lagti hai"]),
    ("net_sales", "Gross sales, returns and net sales",
     "Gross sales are the bills you made after discounts. Returns from customers are taken off to give net sales. "
     "Questions and reports about sales use net sales, so a returned item does not count as sold.",
     ["net sale kya hai", "return sale mein se minus hota hai"]),
    ("reversal", "Correcting a wrong entry",
     "A posted entry is never edited or deleted. To fix it, you reverse it, which posts an opposite entry, and you "
     "can post a corrected replacement. The reversal counts on the day you make it, so yesterday's figures still "
     "show the original entry and today's show the reversal.",
     ["galat entry kaise theek karein", "entry delete kaise karein"]),
    ("sales_return", "When a customer returns goods",
     "Record a sales return against the original bill. Choose resalable if the item goes back on the shelf, or "
     "damaged if it does not; damaged goods are counted as a loss. The return first reduces what the customer owes "
     "you, and only the rest is paid back to them.",
     ["gahak ne maal wapas kiya", "return kaise darj karein"]),
    ("supplier_return", "Returning goods to a supplier",
     "Record a supplier return against the original purchase, with the credit the supplier gives. The credit first "
     "reduces what you owe that supplier. If the supplier gives no credit, the goods are booked as a loss and you "
     "must write a reason.",
     ["supplier ko maal wapas", "company ko return"]),
    ("receivable", "How a customer's balance (udhaar) is worked out",
     "A customer's balance starts with any old debt you entered, adds the unpaid part of each bill, and takes off "
     "every payment they made and every return credited to them. The statement lists each of these with a running "
     "balance.",
     ["udhaar kaise banta hai", "customer ka balance kahan se aaya"]),
    ("payable", "What you owe a supplier",
     "What you owe a supplier starts with any old balance you entered, adds the unpaid part of each purchase, and "
     "takes off your payments and any credit for returned goods.",
     ["supplier ka kitna dena hai kaise pata chalta hai"]),
    ("tenders", "Cash, bank and wallet",
     "Money is kept in three places: cash in the till, bank, and mobile wallet. A sale or payment can be split "
     "across them. Each has its own book with an opening balance, every entry, and the closing balance.",
     ["galla aur bank alag kyun hain", "jazzcash ka hisaab"]),
    ("opening", "Starting balances",
     "When you start, enter what you already have: cash, bank and wallet balances, stock with its cost, and old "
     "debts customers owe you or you owe suppliers. Each is an opening entry you approve once.",
     ["shuru ka balance kaise dalein", "purana udhaar kaise likhein"]),
    ("stock_count", "Counting stock",
     "When you count an item, enter the counted quantity. If it is less than the books expect, the missing units "
     "are booked as a loss at average cost. If it is more, you type the value of the extra units.",
     ["ginti kaise karein", "stock kam nikla"]),
    ("expense_categories", "Expense categories",
     "Expenses go in one of nine categories: rent, utilities, wages, transport, cleaning, packaging, repairs, fees "
     "and other. Electricity and gas bills are utilities.",
     ["kharcha kis khane mein jaye", "bijli ka bill kahan likhein"]),
    ("typing_entry", "Recording a sale or purchase in your own words",
     "Type or say the entry in Roman Urdu, Urdu or English. The app reads it and shows a card with the items, "
     "customer and amounts. Check the card, fix anything, and approve it. Nothing is written to the books until you "
     "approve.",
     ["entry kaise karein", "bol kar sale kaise likhein"]),
    ("spoken_amounts", "Amounts said in words",
     "If you say a price in words, like pachpan, the card does not fill it in by itself. It suggests the amount "
     "and you tap to use it, so a misheard number never reaches your books unseen.",
     ["paisay khali kyun hain", "rupay khud kyun nahi bharte"]),
    ("approval", "Approving an entry",
     "Every entry is a draft until you approve it. Approval posts it once; pressing again does not post it twice. "
     "Only the shop owner can approve.",
     ["approve ka matlab", "entry pakki kaise hoti hai"]),
    ("ask_limits", "What questions cannot answer",
     "Questions read what is already in your books. They cannot tell you the future, when a customer will pay, or "
     "prices outside your shop, and they never change your books. To change something, make an entry or a "
     "correction.",
     ["yeh kya nahi bata sakta"]),
    ("dates", "Days, weeks and months",
     "Dates follow Pakistan time. A week runs Monday to Sunday, so 'this week' starts on Monday. 'Yesterday' means "
     "the previous calendar day. An entry belongs to the day it was approved.",
     ["hafta kab shuru hota hai", "din kab badalta hai"]),
    ("discount", "Discounts on a bill",
     "A discount on a whole bill is shared across its items in proportion to their amounts, so each item's sale "
     "figure is after its share of the discount.",
     ["discount kaise lagta hai", "riayat"]),
    ("evidence", "Where a figure comes from",
     "Every figure in a report or an answer opens the entries behind it, with their dates, so you can check it "
     "line by line.",
     ["yeh raqam kahan se aayi"]),
    ("roles", "Owner and viewer",
     "The owner can make entries, approve them and ask questions. A viewer can only look at the books.",
     ["dusre bande ko access", "viewer kya kar sakta hai"]),
    ("allocation", "Paying against a bill",
     "A customer's payment can be set against a particular bill, or left general, in which case it reduces their "
     "balance as a whole.",
     ["kis bill ki payment hai"]),
    ("stock_value", "Value of stock",
     "Stock value is the quantity of each item you hold times its average cost, added up. It is what the goods "
     "cost you, not what you would sell them for.",
     ["maal ki value", "dukaan mein kitne ka maal hai kaise nikalta"]),
    ("refused_entry", "Why an entry was refused",
     "An entry is refused if it would make cash, bank or wallet go below zero, or sell more of an item than you "
     "have. Check the opening balances and earlier entries, then try again.",
     ["entry kyun nahi hui", "stock kam hai error"]),
    ("new_records", "Adding items, customers and other names",
     "Add a new item or customer from the catalogue. You can give it other names, like doodh and دودھ for Milk, so "
     "the app recognises the way you say it.",
     ["naya gahak kaise banayein", "item ka doosra naam"]),
]

QUERIES = {  # id: (Roman Urdu, Urdu script, English)
    "profit": ("mera munafa kis hisaab se nikalta hai?", "میرا منافع کیسے نکالا جاتا ہے؟",
               "How does the app calculate my profit?"),
    "profit_low": ("sale achi thi phir bhi nuqsan kyun dikha raha hai?", "سیل اچھی تھی پھر بھی نقصان کیوں؟",
                   "Why is my profit negative this month?"),
    "average_cost": ("cheeni ki lagat kaunsi qeemat se lagti hai?", "چینی کی لاگت کس قیمت سے لگتی ہے؟",
                     "Which purchase price is used as the cost of an item?"),
    "net_sales": ("wapas aaya maal sale mein ginta hai ya nahi?", "واپس آیا مال سیل میں گنا جاتا ہے؟",
                  "Do returned goods count in my sales?"),
    "reversal": ("ghalat bill ban gaya, ab kya karun?", "غلط بل بن گیا، اب کیا کروں؟",
                 "I posted a wrong sale, how do I undo it?"),
    "sales_return": ("gahak kharab doodh wapas le aaya, kaise likhun?", "گاہک خراب دودھ واپس لایا، کیسے لکھوں؟",
                     "A customer brought back a broken item, what do I do?"),
    "supplier_return": ("dealer ko expire maal wapas kiya hai", "ڈیلر کو خراب مال واپس کیا ہے",
                        "How do I send goods back to the wholesaler?"),
    "receivable": ("Aslam ka udhaar itna kaise ho gaya?", "اسلم کا ادھار اتنا کیسے ہو گیا؟",
                   "How is a customer's outstanding amount calculated?"),
    "payable": ("Noor walon ka bakaya kaise jorra jata hai?", "نور والوں کا بقایا کیسے جوڑا جاتا ہے؟",
                "How is the amount I owe a supplier worked out?"),
    "tenders": ("easypaisa aur galle ke paise alag kaise dikhte hain?", "ایزی پیسہ اور گلے کے پیسے الگ کیسے؟",
                "Can one sale be paid partly in cash and partly by bank?"),
    "opening": ("app naya shuru kiya, pehle ka maal aur paisa kaise daalun?", "پہلے سے موجود مال اور پیسہ کیسے ڈالوں؟",
                "How do I enter the stock and cash I already had?"),
    "stock_count": ("shelf pe anday kam nikle, kya karun?", "شیلف پر انڈے کم نکلے، کیا کروں؟",
                    "What happens when my physical count is lower than the books?"),
    "expense_categories": ("gas ka bill kis kharche mein daalun?", "گیس کا بل کس خرچے میں ڈالوں؟",
                           "Which category should a rickshaw fare go under?"),
    "typing_entry": ("bol ke sale kaise darj hoti hai?", "بول کر سیل کیسے درج ہوتی ہے؟",
                     "How do I record a sale by typing a sentence?"),
    "spoken_amounts": ("maine 'pachpan' kaha tha, rate khud kyun nahi aaya?", "میں نے پچپن کہا تھا، ریٹ خود کیوں نہیں آیا؟",
                       "Why didn't the card fill in the price I said in words?"),
    "approval": ("approve do dafa dab gaya, entry double to nahi hui?", "منظور دو بار دب گیا، اندراج دو بار تو نہیں ہوا؟",
                 "If I press approve twice, is the entry posted twice?"),
    "ask_limits": ("kya yeh bata sakta hai ke kal kitna bikega?", "کیا یہ بتا سکتا ہے کہ کل کتنا بکے گا؟",
                   "Can questions predict future sales?"),
    "dates": ("'is hafte' kis din se shuru hota hai?", "'اس ہفتے' کس دن سے شروع ہوتا ہے؟",
              "Which day does a week start on in reports?"),
    "discount": ("poore bill pe 80 ki riayat di, har cheez pe kaise batti?", "پورے بل پر رعایت ہر چیز پر کیسے بٹی؟",
                 "How is a discount on the whole bill split between items?"),
    "evidence": ("yeh 4160 ki raqam kin entries se bani hai?", "یہ رقم کن اندراجات سے بنی ہے؟",
                 "How can I check which entries make up a figure?"),
    "roles": ("mera beta sirf dekh sake, entry na kar sake, ho sakta hai?", "میرا بیٹا صرف دیکھ سکے، یہ ممکن ہے؟",
              "Can my helper view the books without approving entries?"),
    "allocation": ("Aslam ne paise diye, kis bill mein jayenge?", "اسلم نے پیسے دیے، کس بل میں جائیں گے؟",
                   "Does a customer's payment go against a specific invoice?"),
    "stock_value": ("dukaan ke maal ki qeemat bechne wale rate pe hai ya khareed pe?", "مال کی قیمت خرید پر ہے یا فروخت پر؟",
                    "Is my stock valued at cost or at selling price?"),
    "refused_entry": ("sale save kyun nahi ho rahi, keh raha hai stock nahi hai", "سیل محفوظ کیوں نہیں ہو رہی؟",
                      "Why was my sale rejected saying not enough stock?"),
    "new_records": ("naya item 'surf' kaise add karun?", "نیا آئٹم کیسے شامل کروں؟",
                    "How do I teach the app another name for an item?"),
}

NONE = [  # no passage answers these
    "app ka password kaise badlein?", "printer se bill kaise nikalein?", "GST kitna lagta hai cheeni pe?",
    "Lahore mein aaj cheeni ka rate kya hai?", "ایپ کا اردو ورژن کب آئے گا؟", "Can I export my data to Excel?",
    "bank loan ke liye statement kaise banayein?", "WhatsApp pe gahak ko bill bhej sakte hain?",
    "How many shops use this app?", "dukaan ka insurance kaise karwayein?",
]

if __name__ == "__main__":
    here = Path(__file__).parent
    with (here / "kb_pilot.jsonl").open("w", encoding="utf-8") as f:
        for pid, title, text, asks in KB:
            f.write(json.dumps({"id": pid, "title": title, "text": text, "asks": asks}, ensure_ascii=False) + "\n")
    assert set(QUERIES) == {k[0] for k in KB}
    with (here / "help_queries.jsonl").open("w", encoding="utf-8") as f:
        n = 0
        for pid, forms in QUERIES.items():
            for form, text in zip(("ru", "ur", "en"), forms):
                n += 1
                f.write(json.dumps({"id": f"K{n:03d}", "text": text, "form": form, "gold": pid},
                                   ensure_ascii=False) + "\n")
        for text in NONE:
            n += 1
            f.write(json.dumps({"id": f"K{n:03d}", "text": text, "form": "mixed", "gold": None},
                               ensure_ascii=False) + "\n")
    print(len(KB), "passages,", n, "queries")
