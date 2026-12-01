# SmartStudy AI presentation and viva guide

## Project ko 30 seconds mein samjhao

SmartStudy AI ek personalized study assistant hai. User subject aur topics select karta hai, apna confidence batata hai aur available study time deta hai. Subject ki PDF ho to upload kar sakta hai, lekin PDF compulsory nahi hai. System selected topics ke relevant short notes aur time ke andar ek study schedule deta hai. Prerequisite topics pehle aate hain, aur completed sessions ka record save hota hai.

## Presentation ke liye six sections

### 1 Problem

Students ke paas notes hote hain, lekin limited time mein kya aur kitna padhna hai, ye decide karna difficult hota hai. Hamara project topic selection, relevant notes aur time planning ko ek workflow mein rakhta hai.

### 2 Inputs and outputs

Inputs: subject, topics, confidence, available minutes, optional PDF.

Outputs: study sequence, har topic ka allocated time, useful notes with explanations, worked example, common mistakes, answered practice, recap, aur saved history. Notes ki depth user Match my time, Quick revision ya More detailed se choose kar sakta hai.

### 3 Technology

Frontend Streamlit mein hai. Processing Python mein hai. SQLite catalogue aur study history store karta hai. pypdf PDF text read karta hai. scikit-learn ka TF-IDF aur cosine similarity PDF se topic-relevant sentences choose karte hain.

### 4 Main algorithm

Selected topic ka confidence low ho to uski study need zyada hoti hai. Configured difficulty bhi priority mein thoda contribute karti hai. Prerequisite graph se valid order nikalta hai. Planner available minutes se zyada time allocate nahi karta. Notes ka detail level allocated time ke according adjust hota hai.

### 5 Live demonstration

1. DBMS select karo. Topic search mein Normalization ya Functional Dependencies type karo.
2. Confidence 2/5 aur time 45 minutes set karo. Agar fundamentals pehle se aate hain, prerequisite familiarity checkbox choose karo; otherwise refresher order dikhane ke liye unchecked rakho.
3. PDF ke bina plan generate karo. Explain karo ki built-in notes se feature independently kaam karta hai.
4. Schedule mein order aur minute total dikhao. Short notes open karke definition, concept explanation, worked steps, common mistakes aur practice-answer reveal dikhao. Reading estimate sirf estimate hai; example solve karna extra time le sakta hai.
5. Ek session start karo. Actual study time explicitly record karke Complete session click karo.
6. My progress mein saved action dikhao. Explain karo ki ye study effort hai, mastery ka claim nahi.
7. Relevant text PDF ke saath new plan banao. Extracted points ke page numbers dikhao.
8. Subject switch karke OS/CN/ML topic search dikhao; pehle subject ka plan dusre subject mein nahi dikhna chahiye.
9. Adjust inputs se More detailed choose karke naya plan banao. Purana plan history mein preserved dikhana. Download study pack open karke complete notes aur Print → Save as PDF dikha sakte ho.

### 6 Limitations and future work

Confidence self-reported hai. Topic coverage broad hai, har university ka exact syllabus nahi. Time estimates configurable demo values hain. Scanned PDF ke liye OCR chahiye. TF-IDF keywords aur term weights use karta hai; full semantic understanding ya fact-checking nahi karta. Future work mein teacher-reviewed question bank, actual assessment data, OCR aur supervised models add kiye ja sakte hain.

## Common viva questions

### ML kahan use hua hai?

Optional PDF text retrieval mein. TF-IDF text ko numeric vectors mein convert karta hai, aur cosine similarity selected topic ke relevant sentences rank karti hai. Ye unsupervised NLP pipeline hai.

### TF-IDF ka matlab kya hai?

Term Frequency–Inverse Document Frequency. Jo word sentence mein useful hai aur har jagah common nahi hai, usko relatively zyada weight milta hai. Hum unigram aur bigram features use karte hain.

### Cosine similarity kya compare karti hai?

Do numeric vectors ki direction. Topic query aur sentence ka representation similar ho to similarity score zyada aata hai. Ye truth ya factual correctness ka score nahi hai.

### Training data kahan hai?

Is version mein labelled student-performance dataset nahi hai. PDF ke candidate sentences aur topic query se vocabulary aur IDF weights fit hote hain. Built-in notes ke liye labelled training ki zarurat nahi. Isliye classification accuracy ka claim nahi karte.

### Decision Tree ya Random Forest kyun nahi?

User ka current requirement confidence aur time se notes/schedule banana hai. Reliable measured labels ke bina performance classifier train karna misleading hota. Isliye actual requirement ke liye simple text retrieval aur explainable scheduling choose kiya. Synopsis reference tha, fixed final scope nahi.

### Confidence score kya hai?

User ka self-rating, 1 se 5. Ye quiz marks ya measured proficiency nahi hai. Confidence se planning emphasis change hota hai.

### Priority formula kya hai?

Need = (5 - confidence)/4. Normalized difficulty = (difficulty - 1)/4. Priority = 0.75 × need + 0.25 × normalized difficulty. Dono values 0 se 1 range mein aati hain. Coefficients simple demonstration choices hain, experimentally optimized values nahi.

### Prerequisites kaise handle hote hain?

Topics ek directed dependency graph banate hain. Cycle ho to validation error milta hai. Required prerequisites dependent topic se pehle schedule hote hain. Time insufficient ho to dependent topic defer hota hai aur reason show hota hai.

### Agar 5 minutes mein advanced topic select kiya?

Planner full mastery ka promise nahi karta. Required foundations fit na hon to useful foundation ya deferral show hota hai. Agar learner prerequisites already familiar mark karta hai, selected topic ka brief recap diya ja sakta hai.

### Notes AI generate karta hai?

Built-in notes authored summaries hain. PDF mode original relevant sentences extract karta hai. Ye generative chatbot nahi hai. Sources clearly label kiye gaye hain.

### Notes ki length kaise decide hoti hai?

Match my time mode mein har topic ke allocated minutes se soft word budget choose hota hai: 7 minutes tak compact, 8–19 minutes focused, aur 20 minutes se fuller notes. Complete example ya explanation beech mein truncate nahi hota. Low confidence explanatory support ko priority deta hai; high confidence practice ko. More detailed mode full available sections include karta hai, lekin schedule ka time budget same rehta hai.

### Reading time aur study time mein difference?

Reading estimate words/180 se approximate minutes nikalta hai aur answers bhi count karta hai. Ye measured student reading speed nahi hai. Example solve karna, recall aur practice reading se alag effort hai; isliye scheduled Learn/Practice/Recall parts bhi dikhte hain.

### Dark UI kaise banaya?

Streamlit ke native dark theme configuration se widgets, sidebar aur text ka base colour set hota hai. Scoped CSS se navy surfaces, mint accents, cards, readable notes aur responsive spacing add hoti hai. Charts aur downloaded HTML pack ka theme bhi match karta hai; print version paper ke liye light background use karta hai.

### PDF ka relevant content na mile to?

Honest fallback: app batata hai ki matching readable text nahi mila aur built-in notes dikhata hai. PDF compulsory nahi hai.

### Session complete hone par mastery badh jati hai?

Nahi. Actual minutes aur completion action save hote hain. Confidence after study optional self-report hai. Objective knowledge improvement ke liye actual assessment chahiye.

### SQLite kyun?

Small local mini project ke liye setup simple hai. Separate database server ki zarurat nahi. Transactions, foreign keys aur parameterized SQL se consistent persistence milta hai.

### Application restart ke baad kya bachta hai?

Profiles, catalogues, original saved plans, notes, session status aur recorded minutes SQLite mein retain hote hain. Raw PDF files database mein retain nahi hote.

### Testing mein kya check kiya?

Input validation, prerequisite ordering, cycles, budget limits, PDF extraction/relevance/page citations, subject/profile isolation, transactional saving, repeated completion, saved history, and real Streamlit user journeys. Exact test results implementation report mein hain.

## Code ko explain karne ka order

`app.py` se input flow dikhana. Phir `catalog.py` se topic data, `planner.py` se schedule, `notes.py` se TF-IDF retrieval, aur `db.py` se saving explain karna. `exports.py` downloaded study pack banata hai. Har file ka clear role hai, isliye presentation mein poora application ek saath explain karne ki zarurat nahi.

## Claims jo presentation mein nahi karne

Real student dataset se trained prediction, guaranteed marks improvement, automatic full-syllabus mastery, teacher-validated duration estimates, ya unmeasured model accuracy claim mat karna. Jo app actually karta hai wahi clearly dikhana.
