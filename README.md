# Nouri — Humanitarian Food Logistics Platform

**Nouri** is an early-stage software project focused on reducing food waste and improving access to food for communities in need. The platform is designed to match **surplus food from businesses** with **shelters, charities, and families**, making the donation process simple, safe, and efficient.

This repository currently contains the **Python backend prototype**, which serves as the foundation for a future full-stack web application.

---

## Overview

The goal of Nouri is to create a seamless workflow for food donations — from creation to matching to pickup.  
The system models:

- Donations offered by businesses  
- Requests submitted by shelters  
- Internal matching logic  
- Safety and storage considerations  
- Transaction history for future reporting  

Nouri is a long-term learning project guiding my progression into full-stack development, SQL databases, APIs, and eventually front-end development.

---

## Current Functionality (Backend Prototype)

### Donation & Request Modeling
- Structured representations of donations and shelter requests  
- Support for storage types (hot, cold, frozen, shelf-stable)  
- Handling of expirations, availability windows, and quantities  

### Wizard-Based Input Flows
- Multi-step guided workflows  
- Input validation at each stage  
- Clear, user-friendly terminal prompts  

### Matching Logic
- Basic matching based on:
  - Food category/type  
  - Quantity  
  - Storage requirements  
  - Availability windows  
- Records matches for future auditing  

### Safety & Time Constraints
- Timestamping donations and requests  
- Laying groundwork for safe handling rules  
- Planning for auto-expiration and notifications  

### Transactions (In Progress)
- Storing completed matches  
- Foundation for future summaries, donor reports, and tax documentation  

---

## Development Roadmap

This project follows a structured roadmap as I expand my skills from backend programming into full-stack engineering.

### Phase 1–3: Core Python Backend (Current Stage)
- Refine data structures and validation  
- Expand matching logic  
- Improve error handling and edge-case coverage  
- Build basic reporting features  

### Phase 4: Database Integration
- Implement SQLite for persistence  
- Design relational schemas for:
  - Businesses  
  - Shelters  
  - Donations  
  - Requests  
  - Transactions  
- Add querying and historical reports  

### Phase 5: Flask Web Interface
- Convert backend logic into Flask API endpoints  
- Initial HTML forms for:
  - Submitting donations  
  - Submitting requests  
  - Viewing matches and histories  

### Phase 6–7: Modern Frontend Development
- Introduce JavaScript and eventually React  
- Replace console flows with guided UI interfaces  
- Build dashboards with stats, history, and documentation  
- Explore analytics for demand and surplus forecasting  

---

## Tech Stack

**Current:**  
- Python 3  
- Standard Library (`datetime`, etc.)  
- CLI/terminal interface  

**Planned:**  
- SQLite → PostgreSQL  
- Flask or FastAPI  
- JavaScript → React  
- HTML/CSS  
- Reporting and analytics modules  

---

## Running the Project

> *As development continues, file names and structure may evolve. Instructions will be updated accordingly.*

Basic usage:

```bash
# Clone the repository
git clone https://github.com/CGarrett93/nouri
cd nouri

# Run the main script (example name; update if different)
python nouri.py
