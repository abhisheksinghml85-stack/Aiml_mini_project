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

Frontend HTML, CSS aur JavaScript mein hai. Flask Python routes handle karta hai. SQLite catalogue, bookmarks aur study history store karta hai. pypdf PDF text read karta hai. scikit-learn se Logistic Regression, Decision Tree aur Random Forest train kiye hain. Subjects page par ye models study question ke liye topics rank karte hain.

### 4 Main algorithm

Selected topic ka confidence low ho to uski study need zyada hoti hai. Configured difficulty bhi priority mein thoda contribute karti hai. Prerequisite graph se valid order nikalta hai. Planner available minutes se zyada time allocate nahi karta. Notes ka detail level allocated time ke according adjust hota hai.

### 5 Live demonstration

1. **Subjects → ML** kholo. **Search model** mein **Random Forest** select karo aur `separate categories with a maximum margin` search karo. **Support Vector Machines** pehla result hai. Decision Tree mein bhi is query ka expected first result SVM hai. Models compare karne ke liye held-out scores dikhao. Phir study plan ke demo ke liye DBMS mein Normalization ya Functional Dependencies select karo.
2. Confidence 2/5 aur time 45 minutes set karo. Agar fundamentals pehle se aate hain, prerequisite familiarity checkbox choose karo; otherwise refresher order dikhane ke liye unchecked rakho.
3. PDF ke bina plan generate karo. Explain karo ki built-in notes se feature independently kaam karta hai.
4. Schedule mein order aur minute total dikhao. Short notes open karke definition, concept explanation, worked steps, common mistakes aur practice-answer reveal dikhao. Reading estimate sirf estimate hai; example solve karna extra time le sakta hai.
5. Ek session start karo. Actual study time explicitly record karke Complete session click karo.
6. Study Plan mein saved progress dikhao. Ye study effort record karta hai.
7. Relevant text PDF ke saath new plan banao. Extracted points ke page numbers dikhao.
8. Subject switch karke OS/CN/ML topic search dikhao; pehle subject ka plan dusre subject mein nahi dikhna chahiye.
9. Adjust inputs se More detailed choose karke naya plan banao. Purana plan history mein preserved dikhana. Download study pack open karke complete notes aur Print → Save as PDF dikha sakte ho.

### 6 Limitations and future work

Confidence self-reported hai. Topic coverage broad hai, har university ka exact syllabus nahi. Time estimates configurable demo values hain. Scanned PDF ke liye OCR chahiye. Search ke scores catalogue questions se measure hue hain. Real student searches ki evaluation abhi baaki hai.

## Common viva questions

### ML kahan use hua hai?

Subjects search mein supervised ML use hota hai. Har candidate topic ke liye model ko chaar numbers milte hain. Topic name aur aliases se word match aur character match, notes se word match, aur notes mein query ke kitne terms milte hain. Model in numbers se relevance score deta hai. Optional PDF retrieval mein TF-IDF aur latent semantic analysis bhi use hote hain.

### TF-IDF ka matlab kya hai?

Term Frequency–Inverse Document Frequency. Jo word sentence mein useful hai aur har jagah common nahi hai, usko relatively zyada weight milta hai. Hum unigram aur bigram features use karte hain.

### Cosine similarity kya compare karti hai?

Do numeric vectors ki direction. Topic query aur sentence ka representation similar ho to similarity score zyada aata hai. Ye truth ya factual correctness ka score nahi hai.

### Training data kahan hai?

Catalogue ke 245 topics se 979 questions mile. Har question ko usi subject ke topics ke saath pair kiya. Jis topic ka question tha, us pair ka label 1 tha. Baaki pairs ka label 0 tha. Comparison ke liye training mein 775 questions aur test mein 204 questions the. Ek source topic ke saare questions ek hi split mein rakhe. Final saved models ko saare 979 questions par dobara train kiya.

### Teen models kaise kaam karte hain?

- **Logistic Regression** har input ka weight seekhti hai aur unko combine karke topic ka score banati hai.
- **Decision Tree** yes/no conditions seekhta hai, jaise notes ka word match ek threshold se upar hai. Har branch agle question ya final score tak le jaati hai.
- **Random Forest** aise 48 trees train karta hai. Har tree training rows ke resampled set se seekhta hai aur har split par features ka random subset consider karta hai. App sab trees ke scores ka average lekar topics rank karta hai.

### Kaunsa model best perform karta hai?

204 held-out questions par Top-1 scores Logistic Regression 69.61%, Random Forest 70.10%, Decision Tree 67.16%, aur TF-IDF baseline 50.98% the. Logistic Regression default hai kyunki Top-3 after cutoff mein iska score sabse achha tha, 81.86%. Expanded features mein full explanation aur best matching explanation section ki similarity bhi hai. [Evaluation results](../smartstudy/topic_model.json)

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

### StudyDesk UI kaise banaya?

CSS navy navigation, pastel subject cards, readable notes aur responsive spacing handle karta hai. JavaScript topic search aur confidence controls update karta hai. Downloaded HTML pack browser se PDF mein print kar sakte ho.

### PDF ka relevant content na mile to?

Honest fallback: app batata hai ki matching readable text nahi mila aur built-in notes dikhata hai. PDF compulsory nahi hai.

### Session complete hone par mastery badh jati hai?

Nahi. Actual minutes aur completion action save hote hain. Confidence after study optional self-report hai. Objective knowledge improvement ke liye actual assessment chahiye.

### SQLite kyun?

Small local mini project ke liye setup simple hai. Separate database server ki zarurat nahi. Transactions, foreign keys aur parameterized SQL se consistent persistence milta hai.

### Application restart ke baad kya bachta hai?

Profiles, catalogues, original saved plans, notes, session status aur recorded minutes SQLite mein retain hote hain. Raw PDF files database mein retain nahi hote.

### Testing mein kya check kiya?

Input validation, prerequisite ordering, cycles, budget limits, PDF extraction aur page citations, subject aur profile filtering, transactional saving, repeated completion, saved history aur web routes test kiye gaye hain.

## Code ko explain karne ka order

`app.py` se input flow dikhana. `train_topic_model.py` mein question labels, train/test split aur teen models ki training dikhao. `topic_model.py` mein features aur saved model se ranking dikhao. `planner.py` schedule banata hai, `notes.py` PDF excerpts rank karta hai aur `db.py` study sessions save karta hai.

## Claims jo presentation mein nahi karne

Real student dataset se trained prediction, guaranteed marks improvement, automatic full-syllabus mastery, teacher-validated duration estimates, ya unmeasured model accuracy claim mat karna. Jo app actually karta hai wahi clearly dikhana.
