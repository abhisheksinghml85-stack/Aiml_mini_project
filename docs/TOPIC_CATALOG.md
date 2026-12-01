# SmartStudy AI topic catalogue

245 topics across four subjects. These are broad undergraduate revision topics; university syllabi can differ.

## DBMS Database Management Systems

### Foundations

- Introduction to DBMS
- Three-Schema Architecture and Data Independence
- Database Models and Schemas
- Relational Model
- Keys in Relational Databases
- Integrity Constraints

### Conceptual Design

- Entity-Relationship Model
- ER Cardinality and Participation
- Weak Entities and Extended ER
- Mapping ER Diagrams to Tables

### Query Languages

- Relational Algebra
- Tuple and Domain Relational Calculus

### SQL

- SQL Data Definition Language
- SQL Inserts, Updates, and Deletes
- SQL SELECT, Filtering, and Ordering
- SQL Joins
- SQL Aggregation, GROUP BY, and HAVING
- SQL Subqueries and EXISTS
- NULL and Three-Valued SQL Logic
- Views and Materialized Views
- Triggers and Stored Procedures

### Database Design

- Functional Dependencies
- Attribute Closure and Candidate-Key Discovery
- Minimal Cover of Functional Dependencies
- Redundancy, Anomalies, and Normalisation
- First Normal Form (1NF)
- Second Normal Form (2NF)
- Third Normal Form (3NF)
- Boyce-Codd Normal Form (BCNF)
- Lossless Join and Dependency Preservation
- Multivalued Dependencies and 4NF
- Join Dependencies and 5NF

### Transactions

- Transactions and ACID Properties
- Transaction Schedules
- Conflict Serializability and Precedence Graphs
- View Serializability
- Recoverable, Cascadeless, and Strict Schedules
- Locking and Two-Phase Locking
- Timestamp-Based Concurrency Control
- Multiversion Concurrency Control
- Isolation Levels and Concurrency Anomalies
- Database Deadlocks and Prevention

### Storage and Queries

- Files, Pages, and Record Organisation
- Database Indexes and Access Paths
- B+ Tree Indexes
- Static and Dynamic Hashing
- Buffer Pool Management
- Query Processing and Join Algorithms
- Query Optimisation and Cost Estimation

### Recovery and Distribution

- Write-Ahead Logging and Crash Recovery
- Checkpoints and Backup Recovery
- Distributed Databases and Fragmentation
- Two-Phase Commit
- Replication and Consistency Trade-offs
- CAP Theorem and Partition Trade-offs

### Advanced Applications

- NoSQL Database Models
- Database Security and SQL Injection Prevention
- Data Warehousing, OLAP, and Star Schemas

## OS Operating Systems

### OS Foundations

- Introduction to Operating Systems
- Types of Operating Systems
- Kernel Structures and OS Architecture
- System Calls and User-Kernel Modes
- Interrupts, Exceptions, and Traps

### Processes and Threads

- Processes and Program Execution
- Process States and State Transitions
- Process Control Blocks and Context Switching
- Process Creation, fork, exec, and wait
- Threads and Multithreading
- User Threads and Kernel Threads
- Interprocess Communication

### CPU Scheduling

- CPU Scheduling and Performance Measures
- First-Come, First-Served Scheduling
- Shortest Job First and Shortest Remaining Time
- Round-Robin Scheduling
- Priority Scheduling, Aging, and Priority Inversion
- Multilevel Queues and Feedback Scheduling
- Real-Time Scheduling

### Synchronisation

- Race Conditions and the Critical-Section Problem
- Peterson's Two-Process Algorithm
- Atomic Instructions and Memory Ordering
- Mutexes and Spinlocks
- Semaphores
- Monitors and Condition Variables
- Producer-Consumer and Bounded Buffers
- Readers-Writers Problem
- Dining Philosophers Problem

### Deadlocks

- Deadlock Conditions and Resource Graphs
- Deadlock Prevention and Avoidance
- Banker's Algorithm
- Deadlock Detection and Recovery

### Memory Management

- Logical Addresses and Address Translation
- Contiguous Memory Allocation
- Internal and External Fragmentation
- Paging and Page-Frame Translation
- Page Tables and Translation Lookaside Buffers
- Segmentation
- Virtual Memory
- Demand Paging and Page-Fault Handling
- FIFO Page Replacement and Belady's Anomaly
- LRU and Clock Page Replacement
- Optimal Page Replacement
- Thrashing and Frame Allocation
- Working-Set Model and Locality

### Files and Storage

- Files and File Operations
- Directory Structures and File Links
- Contiguous, Linked, and Indexed File Allocation
- Free-Space Management
- Filesystem Metadata, Inodes, and Mounting
- Disk Scheduling Algorithms
- I/O Systems, Drivers, and Buffering
- Direct Memory Access
- RAID Levels and Storage Reliability
- Filesystem Journaling and Crash Consistency

### Protection and Security

- Protection, Access Control, and Least Privilege
- OS Security, Authentication, and Threats

### Advanced OS Concepts

- Virtual Machines and Containers

## CN Computer Networks

### Foundations

- Computer Networks and Network Types
- Network Topologies
- OSI Reference Model
- TCP IP Protocol Suite
- Network Devices
- Circuit and Packet Switching
- Delay Throughput and Bandwidth

### Physical Layer

- Transmission Media
- Digital Encoding and Line Coding
- Analog and Digital Modulation
- Multiplexing Techniques
- Nyquist and Shannon Capacity

### Data Link Layer

- Framing and Data Link Services
- Parity and Internet Checksum
- Cyclic Redundancy Check
- Hamming Codes
- Multiple Access Protocols
- CSMA CD and CSMA CA

### Reliable Links

- Stop and Wait ARQ
- Go Back N ARQ
- Selective Repeat ARQ

### Local Area Networks

- Ethernet and MAC Addressing
- Learning Switches and LAN Forwarding
- Virtual LANs
- Spanning Tree Protocol

### Wireless Networks

- Wireless LANs and Wi Fi
- Mobile Networks and Handover

### Network Layer

- IPv4 Addressing and Header
- IPv4 Subnetting
- CIDR and Route Aggregation
- IPv6 Addressing and Header
- Address Resolution Protocol
- ICMP Ping and Traceroute
- Dynamic Host Configuration Protocol
- Network Address Translation
- Router Forwarding and Queues
- MTU and IP Fragmentation
- Unicast Broadcast and Multicast

### Routing

- Routing and Routing Tables
- Distance Vector Routing
- Link State Routing and Dijkstra
- Routing Information Protocol
- Open Shortest Path First
- Border Gateway Protocol

### Transport Layer

- User Datagram Protocol
- Transmission Control Protocol
- TCP Connection Establishment and Close
- TCP Reliability and Retransmission
- Transport Flow Control
- TCP Congestion Control

### Application Layer

- Sockets Ports and Client Server Communication
- Domain Name System
- HTTP HTTPS and Web Communication
- Email Protocols SMTP POP3 and IMAP
- File Transfer Protocols
- Caching and Content Delivery Networks

### Network Security

- Network Security Principles
- TLS and Digital Certificates
- Firewalls and Intrusion Detection
- Virtual Private Networks

### Network Performance

- Quality of Service and Traffic Shaping

### Modern Networks

- Software Defined Networking

### Network Practice

- Network Troubleshooting

## ML Machine Learning

### Foundations

- Introduction to Machine Learning
- Supervised Unsupervised and Reinforcement Learning
- Features Targets and Dataset Structure

### Mathematical Foundations

- Vectors Matrices and Distance
- Probability and Bayes Theorem

### Data Preparation

- Training Validation and Test Sets
- Data Cleaning and Preprocessing
- Handling Missing Values
- Feature Scaling and Normalization
- Encoding Categorical Variables
- Outliers and Robust Statistics
- Feature Selection
- Feature Engineering

### Evaluation

- Data Leakage and Evaluation Mistakes
- Bias Variance and Generalization
- Overfitting Underfitting and Learning Curves
- Cross Validation
- Hyperparameter Tuning
- Confusion Matrix
- Accuracy Precision Recall and F1
- ROC Curves Precision Recall Curves and AUC
- Regression Evaluation Metrics
- Class Imbalance
- Prediction Probabilities and Calibration

### Regression

- Simple Linear Regression
- Multiple and Polynomial Regression
- Regularization
- Ridge Lasso and Elastic Net

### Optimization

- Gradient Descent

### Classification

- Logistic Regression
- K Nearest Neighbors
- Naive Bayes Classification
- Decision Trees
- Entropy Information Gain and Gini Impurity
- Support Vector Machines
- Kernel Methods

### Ensemble Learning

- Bagging and Bootstrap Sampling
- Random Forests
- Boosting AdaBoost and Gradient Boosting

### Unsupervised Learning

- Introduction to Clustering
- K Means Clustering
- Hierarchical Clustering
- Single Complete Average and Ward Linkage
- DBSCAN
- Evaluating Clusters
- Gaussian Mixture Models and EM

### Dimensionality Reduction

- Principal Component Analysis
- Singular Value Decomposition and LSA

### Pattern Mining

- Association Rules and Apriori

### Applications

- Recommendation Systems

### Natural Language Processing

- Text Preprocessing and Tokenization
- Bag of Words and Count Vectors
- TF IDF Text Features
- Cosine Similarity
- Text Retrieval with TF IDF and Cosine
- Extractive Text Summarization

### Neural Networks

- Artificial Neural Networks
- Neural Network Activation Functions
- Backpropagation
- Convolutional Neural Networks
- Recurrent Networks and LSTM

### Learning Paradigms

- Reinforcement Learning and Q Learning

### Implementation

- Scikit Learn Pipelines
- Saving Models and Reproducibility

### Responsible ML

- Model Interpretation and Feature Importance
- Bias Privacy and Honest ML Reporting
