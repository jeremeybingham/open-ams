# M1 API Field Mapping - UPDATED WITH DATABASE SCHEMA
## Complete Field Definitions from M1_Database_Schema070524.xlsx

**Source**: Official M1 Database Schema (July 5, 2024)  
**Scope**: Association-Centric Mock Server - Local Association POE Perspective

---

## Access Code Legend

| Code | Permission Level | Description |
|------|-----------------|-------------|
| 2 | Member Only | Only the member themselves can update |
| 2* | Member Only (Special) | Member can update, default value provided |
| 3 | POE Full Access | Primary & State associations can update |
| 4 | System Managed | Auto-calculated by system |
| 5 | State/License Authority | State association or license verification |
| 6 | ISC Only | Institute/Society/Council that owns designation/certification |
| 7 | Regional MLS Only | Regional MLS POEs only |
| 8 | NAR Only | National Association only |

---

## 1. MEMBER TABLE (72 fields)

### Primary Key & Identifiers

| Field Name | Type | Length | Required | Access | Validation |
|------------|------|--------|----------|--------|------------|
| MEMBER_ID | INT | 9 | Y | 3 | Must be unique, numeric only |
| PRIMARY_LOCAL_ASSOCIATION_ID | INT | 10 | Y | 3 | Validates for active 4 digit Association ID |
| PRIMARY_STATE_ASSOCIATION_ID | INT | 10 | Y | 3 | Validates for active 4 digit Association ID |
| PRIMARY_OFFICE_ID | INT | 10 | See Notes | 3 | Validates for active Office ID |

**Notes**: 
- MEMBER_ID is 8-9 digits (docs say 8-9, schema says 9 max)
- PRIMARY_OFFICE_ID required for Member Type R and RA

### Personal Information

| Field Name | Type | Length | Required | Access | Validation |
|------------|------|--------|----------|--------|------------|
| FIRST_NAME | VARCHAR | 500 | Y | 3 | 12 character limit* |
| LAST_NAME | VARCHAR | 500 | Y | 3 | 30 character limit* |
| MIDDLE_NAME | VARCHAR | 500 | N | 2 | - |
| GENERATION | VARCHAR | 8 | N | 2 | Jr, Sr, III, etc. |
| PREFERRED_PRONOUN | VARCHAR | 4 | N | 2 | H (he/him), S (she/her), T (they/them) |
| TITLE | VARCHAR | 8 | N | 2 | Dr., Prof., etc. |
| NICK_NAME | VARCHAR | 500 | N | 2 | - |
| BIRTH_DATE | DATE | NULL | N | 2 | MMDDYYYY |
| GENDER | VARCHAR | 20 | N | 2 | F/M |

**Notes**: 
- FIRST_NAME/LAST_NAME have 500 char capacity but validation limits to 12/30 chars
- LAST_NAME: Only first 17 chars used for postal regulations

### Member Classification

| Field Name | Type | Length | Required | Access | Validation |
|------------|------|--------|----------|--------|------------|
| MEMBER_TYPE_CODE | VARCHAR | 4 | Y | 3 | Valid Member Type Code |
| MEMBER_STATUS_CODE | VARCHAR | 4 | Y | 3 | Valid Member Status Code |
| MEMBER_STATUS_DATE | DATETIME2 | NULL | N | 3 | MMDDYYYY |
| MEMBER_SUBCLASS | VARCHAR | 8 | N | 3 | - |
| MEMBER_PRIMARY_IND | VARCHAR | 2 | Y | 3 | P (Primary), S (Secondary) |

**Member Type Codes**:
- R = REALTOR®
- RA = REALTOR® Associate  
- I = Institute Affiliate Member
- A = Affiliate Member

**Member Status Codes** (from schema):
- A = Active
- I = Inactive
- P = Provisional (for associations with Provisional Member Bylaws)
- Additional codes likely: D (Deceased), N (Non-member)

### License Information

| Field Name | Type | Length | Required | Access | Validation |
|------------|------|--------|----------|--------|------------|
| PRIMARY_RE_LICENSE_NUMBER | VARCHAR | 40 | See Notes | 5 | Validates format per state, checks for duplicates |
| PRIMARY_RE_LICENSE_STATE | VARCHAR | 16 | See Notes | 5 | State abbreviation (CA, AZ, IL, etc.) |

**Notes**: Required for Member Type R and RA

### Dates

| Field Name | Type | Length | Required | Access | Validation |
|------------|------|--------|----------|--------|------------|
| JOINED_DATE | DATETIME2 | NULL | Y | 3 | MMDDYYYY |
| LOCAL_JOIN_DATE | DATETIME2 | NULL | N | 3 | MMDDYYYY |
| ORIENTATION_DATE | DATETIME2 | NULL | N | 3 | MMDDYYYY |
| REINSTATEMENT_DATE | DATETIME2 | NULL | N | 3 | MMDDYYYY |

### Flags & Preferences

| Field Name | Type | Length | Required | Access | Validation |
|------------|------|--------|----------|--------|------------|
| DESIGNATED_REALTOR_FLAG | VARCHAR | 2 | * | 4 | Y/N - Auto-filled by system |
| ARBITRATION_ETHICS_PENDING | VARCHAR | 2 | N | 3 | Y/N |
| DIRECT_MARKETING_FLAG | VARCHAR | 2 | * | 2* | Y/N - Default Y, member only |
| DUES_WAIVED_LOCAL_FLAG | VARCHAR | 1 | N | 3 | Y/N |
| DUES_WAIVED_NATIONAL_FLAG | VARCHAR | 1 | N | 3 | Y/N |
| DUES_WAIVED_STATE_FLAG | VARCHAR | 1 | N | 3 | Y/N |
| ON_ROSTER_FLAG | VARCHAR | 2 | N | 3 | Y/N |
| PREVIOUS_NON_MEMBER_FLAG | VARCHAR | 2 | N | 3 | Y/N |
| SPECIAL_DISCOUNT_FLAG | VARCHAR | 2 | N | 3 | Y/N |
| STOP_EMAIL_FLAG | VARCHAR | 2 | N | 3 | Y/N |
| STOP_FAX_FLAG | VARCHAR | 2 | N | 3 | Y/N |
| STOP_PUBLICATION_FLAG | VARCHAR | 2 | N | 3 | Y/N - Stops NAR REALTOR® Magazine |

### Preference Codes

| Field Name | Type | Length | Required | Access | Validation |
|------------|------|--------|----------|--------|------------|
| PREFERRED_MAIL_TYPE_CODE | VARCHAR | 2 | N | 3 | O, F, H, M |
| PREFERRED_PUBLICATION_TYPE_CODE | VARCHAR | 2 | N | 3 | O, F, H, M |
| PREFERRED_PHONE_TYPE_CODE | VARCHAR | 4 | N | 3 | O, H, C, DD |
| PREFERRED_FAX_TYPE_CODE | VARCHAR | 4 | N | 3 | O, PF |

**Preference Code Values**:
- **Mail/Publication**: O (Office Street), F (Office Mailing), H (Home), M (Member Mailing)
- **Phone**: O (Office), H (Home), C (Cell), DD (Direct Dial)
- **Fax**: O (Office Fax), PF (Personal Fax)

### MLS & Field of Business

| Field Name | Type | Length | Required | Access | Validation |
|------------|------|--------|----------|--------|------------|
| MLS | VARCHAR | 16 | N | 7 | Used by Regional MLS POEs for MLS ID |
| SINGLE_OWNED_MLS_STATUS_CODE | VARCHAR | 2 | N | 8 | Y/N - NAR only |
| SINGLE_OWNED_MLS_STATUS_DATE | DATETIME2 | NULL | N | 8 | MMDDYYYY |
| PRIMARY_FIELD_OF_BUSINESS_ID | INT | 10 | N | 3 | Valid Field of Business ID |

### Other Fields

| Field Name | Type | Length | Required | Access | Validation |
|------------|------|--------|----------|--------|------------|
| OCCUPATION_NAME | VARCHAR | 500 | N | 2 | - |
| OFFICE_VOICE_MAIL_EXTENSION_NUMBER | VARCHAR | 8 | N | 3 | - |
| REINSTATEMENT_CODE | VARCHAR | 4 | N | 3 | - |
| WEB_PAGE_ADDRESS | VARCHAR | 500 | N | 2 | - |

### Audit Fields (All tables)

| Field Name | Type | Length | Required | Access |
|------------|------|--------|----------|--------|
| TIMESTAMP_SEQ | INT | 10 | Y | System |
| FIRST_INSERTED_BY | VARCHAR | 16 | Y | System |
| FIRST_INSERTED_DATETIME | DATETIME2 | NULL | Y | System |
| LAST_CHANGED_BY | VARCHAR | 16 | Y | System |
| LAST_CHANGED_DATETIME | DATETIME2 | NULL | Y | System |

---

## 2. MEMBER SECONDARY TABLE (12 fields) ✅ NOW COMPLETE

**Purpose**: Links members to secondary associations (beyond their primary)

| Field Name | Type | Length | Required | Validation |
|------------|------|--------|----------|------------|
| MEMBER_ID | INT | 10 | Y | Valid Member ID |
| ASSOCIATION_ID | INT | 10 | Y | Valid Association ID |
| OFFICE_ID | INT | 10 | Y | Valid Office ID |
| MEMBER_TYPE_CODE | VARCHAR | 4 | Y | Valid Member Type |
| MEMBER_STATUS_CODE | VARCHAR | 4 | Y | Valid Member Status |
| MEMBER_STATUS_DATE | DATETIME2 | NULL | N | MMDDYYYY |
| MEMBER_SUBCLASS | VARCHAR | 8 | N | - |
| LICENSE_STATE | VARCHAR | 16 | N | Valid State abbreviation |
| RE_LICENSE_NUMBER | VARCHAR | 40 | N | Format validated per state |
| ARBITRATION_ETHICS_PENDING | VARCHAR | 2 | N | Y or N |
| DUES_WAIVED_FLAG | VARCHAR | 2 | N | Y or N |
| LOCAL_JOIN_DATE | DATETIME2 | NULL | N | MMDDYYYY |

**Primary Key**: (MEMBER_ID, ASSOCIATION_ID)

**Business Rules**:
- A member can have one PRIMARY association and multiple SECONDARY associations
- Secondary association can see the member but has limited edit rights
- Office ID is the office the member uses when working with this secondary association

---

## 3. MEMBER ADDRESS TABLE (22 fields)

**Purpose**: Stores member addresses (Home, Mail, Office not stored here - in OFFICE table)

| Field Name | Type | Length | Required | Validation |
|------------|------|--------|----------|------------|
| MEMBER_ID | INT | 10 | Y | Valid Member ID |
| ADDRESS_TYPE_CODE | VARCHAR | 4 | Y | Valid Address Type code |
| ADDRESS_LINE_1 | VARCHAR | 200 | See Type | - |
| ADDRESS_LINE_2 | VARCHAR | 100 | N | - |
| ADDRESS_CITY | VARCHAR | 100 | See Type | - |
| ADDRESS_STATE | VARCHAR | 16 | See Type | State abbreviation |
| ADDRESS_ZIP | VARCHAR | 16 | See Type | - |
| ADDRESS_ZIP_6 | VARCHAR | 8 | N | 4-digit ZIP extension |
| ADDRESS_COUNTRY | VARCHAR | 8 | N | Country code |
| COUNTY | VARCHAR | 100 | N | - |

**Address Type Codes**:
- H = Home Address
- M = Member Mailing Address
- (Office addresses stored in OFFICE table, not here)

**Required Fields by Type**: Address Line 1, City, State, ZIP required for Home (H) and Mailing (M) addresses

---

## 4. MEMBER EMAIL TABLE (12 fields)

**Purpose**: Stores member email addresses

| Field Name | Type | Length | Required | Validation |
|------------|------|--------|----------|------------|
| MEMBER_ID | INT | 10 | Y | Valid Member ID |
| EMAIL_TYPE_CODE | VARCHAR | 4 | Y | P, B, T, S |
| EMAIL_ADDRESS | VARCHAR | 100 | Y | Must be unique |
| EMAIL_ADDRESS_STATUS_CODE | VARCHAR | 4 | N | - |

**Email Type Codes**:
- P = Personal Email
- B = Business Email (required for Member Type R and RA)
- T = Team Email
- S = Shared Email

**Business Rules**:
- Business Email required for Member Type R and RA
- Email addresses must be unique across entire system

---

## 5. MEMBER PHONE TABLE (17 fields)

**Purpose**: Stores member phone numbers

| Field Name | Type | Length | Required | Validation |
|------------|------|--------|----------|------------|
| MEMBER_ID | INT | 10 | Y | Valid Member ID |
| PHONE_TYPE_CODE | VARCHAR | 4 | Y | H, C, PF, DD, PG |
| PHONE_COUNTRY_CODE | VARCHAR | 8 | N | - |
| PHONE_AREA_CODE | VARCHAR | 8 | N | - |
| PHONE_NUMBER | VARCHAR | 16 | Y | - |
| PHONE_EXTENSION | VARCHAR | 8 | N | - |

**Phone Type Codes**:
- H = Home Phone
- C = Cell Phone
- PF = Personal Fax
- DD = Direct Dial
- PG = Pager

---

## 6. MEMBER DESIGNATION TABLE (9 fields)

| Field Name | Type | Length | Required | Access | Validation |
|------------|------|--------|----------|--------|------------|
| MEMBER_ID | INT | 10 | Y | 6 | Valid Member ID |
| DESIGNATION_CODE | VARCHAR | 8 | Y | 6 | Valid Designation Code |
| DESIGNATION_STATUS_CODE | VARCHAR | 4 | Y | 6 | Y/N |
| DESIGNATION_STATUS_DATE | DATETIME2 | NULL | N | 6 | MMDDYYYY |

**Primary Key**: (MEMBER_ID, DESIGNATION_CODE)

**Access**: Code 6 = ISC Only (only the ISC that owns the designation can add/edit)

**Common Designation Codes**: ABR, GRI, CRS, SRES, CIPS, CRB, etc. (see reference table)

---

## 7. MEMBER CERTIFICATION TABLE (10 fields)

| Field Name | Type | Length | Required | Access | Validation |
|------------|------|--------|----------|--------|------------|
| MEMBER_ID | INT | 10 | Y | 6 | Valid Member ID |
| CERTIFICATION_CODE | VARCHAR | 8 | Y | 6 | Valid Certification Code |
| COURSE_NUMBER | VARCHAR | 32 | Y | 6 | - |
| ENTERING_ASSOCIATION_ID | INT | 10 | Y | 6 | Valid Association ID |
| COURSE_COMPLETE_DATE | DATETIME2 | NULL | Y | 6 | MMDDYYYY |
| DELIVERY_METHOD_CODE | VARCHAR | 8 | N | 6 | Valid Delivery Method |

**Primary Key**: (MEMBER_ID, CERTIFICATION_CODE, COURSE_NUMBER)

**Access**: Code 6 = ISC Only

**Delivery Method Codes**: AUDIO, CDROM, CLASS, ONLINE, VIDCON, VIDEO

**Common Certification Codes**: PSA, MRP, AHWD, SFR, RSPS, C2EX, etc.

---

## 8. MEMBER COE TABLE (17 fields)

**Purpose**: Code of Ethics training records

| Field Name | Type | Length | Required | Validation |
|------------|------|--------|----------|------------|
| MEMBER_ID | INT | 10 | Y | Valid Member ID |
| COURSE_CODE | VARCHAR | 8 | Y | COEC or COEN |
| CYCLE_NUMBER | VARCHAR | 8 | Y | 6, 7, 8, or NEW |
| YEAR_TAKEN | VARCHAR | 8 | Y | - |
| COURSE_COMPLETION_DATE | DATETIME2 | NULL | Y | MMDDYYYY |
| ENTERING_ASSOCIATION_ID | INT | 10 | Y | Valid Association ID |
| DELIVERY_METHOD_CODE | VARCHAR | 8 | N | Valid Delivery Method |

**Primary Key**: (MEMBER_ID, COURSE_CODE, CYCLE_NUMBER, YEAR_TAKEN)

**Course Codes**:
- COEC = Code of Ethics for Existing Members
- COEN = Code of Ethics for New Members

**Cycle Numbers**:
- 6 = Cycle 6 (2019-2021)
- 7 = Cycle 7 (2022-2024)
- 8 = Cycle 8 (2025-2027)
- NEW = New Member (COEN only)

---

## 9. MEMBER DUES PAYMENT TABLE (18 fields)

| Field Name | Type | Length | Required | Validation |
|------------|------|--------|----------|------------|
| MEMBER_ID | INT | 10 | Y | Valid Member ID |
| BILLING_ASSOCIATION_ID | INT | 10 | Y | Valid Association ID |
| BILLING_YEAR | INT | 10 | Y | - |
| PAYMENT_TYPE_CODE | VARCHAR | 8 | Y | NAR, Local, State |
| DUES_PAID_DATE | DATETIME2 | NULL | Y | MMDDYYYY |
| INCURRING_MEMBER_ID | INT | 10 | Y | Valid Member ID |
| OFFICE_ID | INT | 10 | Y | Valid Office ID |
| PAYMENT_AMOUNT | DECIMAL | 10,2 | Y | - |
| PAYMENT_SOURCE_CODE | VARCHAR | 4 | N | - |
| PRIMARY_ASSOCIATION_ID | INT | 10 | Y | Valid Association ID |
| PRIMARY_STATE_ASSOCIATION_ID | INT | 10 | Y | Valid Association ID |

---

## 10. OFFICE TABLE (49 fields)

### Primary Key & Identifiers

| Field Name | Type | Length | Required | Access | Validation |
|------------|------|--------|----------|--------|------------|
| OFFICE_ID | INT | 10 | Y | 3 | Must be unique |
| PRIMARY_LOCAL_ASSOCIATION_ID | INT | 10 | Y | 3 | Valid Association ID |
| PRIMARY_STATE_ASSOCIATION_ID | INT | 10 | Y | 3 | Valid Association ID |

### Office Information

| Field Name | Type | Length | Required | Access | Validation |
|------------|------|--------|----------|--------|------------|
| OFFICE_BUSINESS_NAME | VARCHAR | 100 | Y | 3 | - |
| OFFICE_FORMAL_NAME | VARCHAR | 100 | N | 3 | - |
| OFFICE_CORPORATE_NAME | VARCHAR | 100 | N | 3 | - |
| OFFICE_STATUS_CODE | VARCHAR | 4 | Y | 3 | A, I, C |
| OFFICE_STATUS_DATE | DATETIME2 | NULL | N | 3 | MMDDYYYY |

**Office Status Codes**:
- A = Active
- I = Inactive
- C = Closed

### Office Relationships

| Field Name | Type | Length | Required | Access | Validation |
|------------|------|--------|----------|--------|------------|
| MAIN_OFFICE_ID | INT | 10 | N | 3 | Valid Office ID |
| PARENT_COMPANY_OFFICE_ID | INT | 10 | N | 3 | Valid Office ID |
| FRANCHISE_OFFICE_ID | INT | 10 | N | 3 | Valid Office ID |
| BILLING_OFFICE_ID | INT | 10 | N | 3 | Valid Office ID |

### Office Contacts

| Field Name | Type | Length | Required | Access | Validation |
|------------|------|--------|----------|--------|------------|
| OFFICE_CONTACT_DR_ID | INT | 10 | N | 3 | Valid Member ID (Designated REALTOR) |
| OFFICE_CONTACT_MANAGER_ID | INT | 10 | N | 3 | Valid Member ID |
| OFFICE_CONTACT_UNLICENSED | VARCHAR | 100 | N | 3 | - |

### Office Details

| Field Name | Type | Length | Required | Access | Validation |
|------------|------|--------|----------|--------|------------|
| BRANCH_TYPE | VARCHAR | 4 | N | 3 | B, H, etc. |
| OFFICE_TYPE_DESCRIPTION | VARCHAR | 4 | N | 3 | F, B, etc. |
| OFFICE_PRIMARY_INDICATOR | VARCHAR | 2 | Y | 3 | P, S |
| CORPORATE_LICENSE_NUMBER | VARCHAR | 40 | N | 3 | - |
| TAX_ID_NUMBER | VARCHAR | 32 | N | 3 | EIN |
| DISTRICT | VARCHAR | 4 | N | 3 | - |
| JOINED_DATE | DATETIME2 | NULL | N | 3 | MMDDYYYY |
| TRANSFER_DATE | DATETIME2 | NULL | N | 3 | MMDDYYYY |
| NM_SALESPERSON_COUNT | INT | 10 | N | 3 | Non-member salespeople count |
| ON_ROSTER_FLAG | VARCHAR | 2 | N | 3 | Y/N |

### Office Contact Information

| Field Name | Type | Length | Required | Access | Validation |
|------------|------|--------|----------|--------|------------|
| OFFICE_EMAIL_ADDRESS | VARCHAR | 100 | N | 3 | - |
| OFFICE_FAX_NUMBER | VARCHAR | 16 | N | 3 | - |
| OFFICE_PHONE_NUMBER | VARCHAR | 16 | N | 3 | - |
| ADDITIONAL_PHONE_NUMBER | VARCHAR | 16 | N | 3 | - |
| WEB_PAGE_ADDRESS | VARCHAR | 500 | N | 3 | - |

### Office Addresses (Embedded in OFFICE table)

**Street Address**:
- STREET_ADDRESS_LINE_1 (VARCHAR 200)
- STREET_ADDRESS_LINE_2 (VARCHAR 100)
- STREET_CITY (VARCHAR 100)
- STREET_STATE (VARCHAR 16)
- STREET_ZIP (VARCHAR 16)
- STREET_ZIP_6 (VARCHAR 8)

**Mailing Address**:
- MAILING_ADDRESS_LINE_1 (VARCHAR 200)
- MAILING_ADDRESS_LINE_2 (VARCHAR 100)
- MAILING_CITY (VARCHAR 100)
- MAILING_STATE (VARCHAR 16)
- MAILING_ZIP (VARCHAR 16)
- MAILING_ZIP_6 (VARCHAR 8)

### Office Flags

| Field Name | Type | Length | Required | Access | Validation |
|------------|------|--------|----------|--------|------------|
| DIRECT_MARKETING_MAIL_FLAG | VARCHAR | 2 | N | 3 | Y/N |
| OFFICE_STOP_FAX_FLAG | VARCHAR | 2 | N | 3 | Y/N |
| OFFICE_STOP_MAIL_FLAG | VARCHAR | 2 | N | 3 | Y/N |
| MLS_ONLINE_STATUS | VARCHAR | 2 | N | 3 | Y/N |
| MLS_ONLINE_STATUS_DATE | DATETIME2 | NULL | N | 3 | MMDDYYYY |

### MLS

| Field Name | Type | Length | Required | Access | Validation |
|------------|------|--------|----------|--------|------------|
| REGIONAL_MLS_ID | INT | 10 | N | 3 | Valid MLS ID |

---

## 11. OFFICE SECONDARY TABLE (5 fields)

**Purpose**: Links offices to secondary associations

| Field Name | Type | Length | Required | Validation |
|------------|------|--------|----------|------------|
| OFFICE_ID | INT | 10 | Y | Valid Office ID |
| ASSOCIATION_ID | INT | 10 | Y | Valid Association ID |
| OFFICE_STATUS_CODE | VARCHAR | 4 | Y | Valid Office Status |
| OFFICE_STATUS_DATE | DATETIME2 | NULL | N | MMDDYYYY |
| NM_SALESPERSON_COUNT | INT | 10 | N | - |

**Primary Key**: (OFFICE_ID, ASSOCIATION_ID)

---

## 12. ASSOCIATION TABLE (45 fields)

### Primary Key & Identifiers

| Field Name | Type | Length | Required | Validation |
|------------|------|--------|----------|------------|
| ASSOCIATION_ID | INT | 10 | Y | Must be unique, 4 digits |
| ASSOCIATION_NAME | VARCHAR | 100 | Y | - |
| ASSOCIATION_TYPE_CODE | VARCHAR | 4 | Y | L, S, R, I |
| ASSOCIATION_STATUS_CODE | VARCHAR | 4 | Y | A, I |
| ASSOCIATION_STATUS_DATE | DATETIME2 | NULL | N | MMDDYYYY |

**Association Type Codes**:
- L = Local Association
- S = State Association
- R = Regional MLS
- I = ISC (Institute, Society, Council)

### Association Hierarchy

| Field Name | Type | Length | Required | Validation |
|------------|------|--------|----------|------------|
| PRIMARY_STATE_ASSOCIATION_ID | INT | 10 | N | Valid Association ID (for Local) |
| ADDITIONAL_JURISDICTIONAL_STATE_ASSOCIATION_ID_1 | INT | 10 | N | Valid Association ID |
| ADDITIONAL_JURISDICTIONAL_STATE_ASSOCIATION_ID_2 | INT | 10 | N | Valid Association ID |
| ADDITIONAL_JURISDICTIONAL_STATE_ASSOCIATION_ID_3 | INT | 10 | N | Valid Association ID |

### Association Leadership

| Field Name | Type | Length | Required | Validation |
|------------|------|--------|----------|------------|
| AE_ID | BIGINT | 19 | Y | Valid Member ID (Association Executive) |
| CURRENT_PRESIDENT_MEMBER_ID | INT | 10 | N | Valid Member ID |
| CURRENT_PRESIDENT_ELECT_MEMBER_ID | INT | 10 | N | Valid Member ID |
| CURRENT_SECRETARY_MEMBER_ID | INT | 10 | N | Valid Member ID |
| CURRENT_TREASURER_MEMBER_ID | INT | 10 | N | Valid Member ID |
| PRIOR_PRESIDENT_MEMBER_ID | INT | 10 | N | Valid Member ID |
| PRIOR_PRESIDENT_ELECT_MEMBER_ID | INT | 10 | N | Valid Member ID |
| PRIOR_SECRETARY_MEMBER_ID | INT | 10 | N | Valid Member ID |
| PRIOR_TREASURER_MEMBER_ID | INT | 10 | N | Valid Member ID |
| FUTURE_PRESIDENT_MEMBER_ID | INT | 10 | N | Valid Member ID |
| FUTURE_PRESIDENT_ELECT_MEMBER_ID | INT | 10 | N | Valid Member ID |
| FUTURE_SECRETARY_MEMBER_ID | INT | 10 | N | Valid Member ID |
| FUTURE_TREASURER_MEMBER_ID | INT | 10 | N | Valid Member ID |
| ELECTION_MONTH | VARCHAR | 4 | N | 1-12 |

### Association Contact Information

| Field Name | Type | Length | Required | Validation |
|------------|------|--------|----------|------------|
| ASSOCIATION_EMAIL_ADDRESS | VARCHAR | 100 | Y | - |
| ASSOCIATION_PHONE_NUMBER | VARCHAR | 16 | Y | - |
| ASSOCIATION_FAX_NUMBER | VARCHAR | 16 | N | - |
| ASSOCIATION_EXECUTIVE_FAX_NUMBER | VARCHAR | 16 | N | - |
| WEB_PAGE_ADDRESS | VARCHAR | 500 | N | - |

### Association Addresses

**Street Address**:
- STREET_ADDRESS_LINE_1 (VARCHAR 200)
- STREET_ADDRESS_LINE_2 (VARCHAR 100)
- STREET_CITY (VARCHAR 100)
- STREET_STATE (VARCHAR 16)
- STREET_ZIP (VARCHAR 16)
- STREET_ZIP_6 (VARCHAR 8)

**Mailing Address**:
- MAILING_ADDRESS_LINE_1 (VARCHAR 200)
- MAILING_ADDRESS_LINE_2 (VARCHAR 100)
- MAILING_CITY (VARCHAR 100)
- MAILING_STATE (VARCHAR 16)
- MAILING_ZIP (VARCHAR 16)
- MAILING_ZIP_6 (VARCHAR 8)

### Other Fields

| Field Name | Type | Length | Required | Validation |
|------------|------|--------|----------|------------|
| LAST_CERTIFICATION_DATE | DATETIME2 | NULL | N | MMDDYYYY |
| COMMERCIAL_AFFILIATE_FLAG | VARCHAR | 2 | N | Y/N |

---

## Key Findings & Corrections from Schema

### 1. **Field Lengths Clarified** ✅
- Member ID: INT(9) - not 8-9 variable length
- Names: VARCHAR(500) but validation limits to 12/30 chars
- Phone numbers: VARCHAR(16) - can store with or without formatting
- Email: VARCHAR(100)

### 2. **Required Fields Clarified** ✅
- Business Email REQUIRED for Member Type R and RA
- Primary Office ID REQUIRED for Member Type R and RA
- License Number/State REQUIRED for Member Type R and RA

### 3. **Access Codes Decoded** ✅
- Code 2 = Member can update (personal info)
- Code 3 = POE can update (most fields)
- Code 4 = System managed (auto-calculated)
- Code 5 = State/License authority
- Code 6 = ISC only (designations/certifications)
- Code 7 = Regional MLS only
- Code 8 = NAR only

### 4. **Member Secondary Structure Confirmed** ✅
Now have complete structure with all 12 fields including:
- Office ID (which office member uses with this association)
- License info specific to this association
- Status fields specific to this association

### 5. **Email & Phone in Separate Tables** ✅
- Not embedded in Member table
- Separate MEMBER_EMAIL and MEMBER_PHONE tables
- Allows multiple emails/phones per member

### 6. **Data Types Corrected** ✅
- Dates: DATETIME2 (SQL Server type)
- Decimals: For payment amounts
- INT vs BIGINT: Most IDs are INT(10), AE_ID is BIGINT(19)

---

## Implementation Impact

### Changes from Original Field Mapping:

1. **Email/Phone Storage**
   - Move to separate tables instead of embedded in Member
   - API responses still embed them (denormalized for response)

2. **Field Lengths**
   - Use actual schema lengths in SQLAlchemy models
   - Add validation for special cases (e.g., FIRST_NAME 12 char limit)

3. **Required Field Logic**
   - Conditional requirements based on Member Type
   - Business Email required for R/RA only

4. **Access Control**
   - Use Access codes to determine who can edit which fields
   - Member can only edit Access=2 fields
   - ISC can only edit Access=6 fields (their designations)

5. **Phone Number Format**
   - Can store as VARCHAR with or without dashes
   - Validation should accept both formats
   - Recommendation: Store without formatting for consistency

---

## Updated SQLAlchemy Model Considerations

```python
# Member table with corrected types
class Member(Base):
    __tablename__ = 'member'
    
    # Primary Key
    member_id = Column(Integer, primary_key=True)  # INT(9)
    
    # Required fields
    first_name = Column(String(500), nullable=False)  # But validate <= 12
    last_name = Column(String(500), nullable=False)   # But validate <= 30
    member_type_code = Column(String(4), nullable=False)
    member_status_code = Column(String(4), nullable=False)
    member_primary_ind = Column(String(2), nullable=False, default='P')
    primary_local_association_id = Column(Integer, ForeignKey('association.association_id'), nullable=False)
    primary_state_association_id = Column(Integer, ForeignKey('association.association_id'), nullable=False)
    joined_date = Column(DateTime, nullable=False)
    
    # Conditionally required (based on member_type_code)
    primary_office_id = Column(Integer, ForeignKey('office.office_id'))
    primary_re_license_number = Column(String(40))
    primary_re_license_state = Column(String(16))
    
    # Optional personal info
    middle_name = Column(String(500))
    generation = Column(String(8))
    preferred_pronoun = Column(String(4))  # H, S, T
    title = Column(String(8))
    nick_name = Column(String(500))
    birth_date = Column(Date)
    gender = Column(String(20))  # F, M
    
    # ... all other fields ...
    
    # Relationships
    emails = relationship('MemberEmail', back_populates='member')
    phones = relationship('MemberPhone', back_populates='member')
    addresses = relationship('MemberAddress', back_populates='member')
    secondaries = relationship('MemberSecondary', back_populates='member')
    designations = relationship('MemberDesignation', back_populates='member')
    certifications = relationship('MemberCertification', back_populates='member')
```

---

## Validation Rules Summary

### Required Field Validation (Conditional on Member Type)

```python
if member_type_code in ['R', 'RA']:
    # These become required
    required_fields = [
        'business_email_address',  # In MEMBER_EMAIL table
        'primary_office_id',
        'primary_re_license_number',
        'primary_re_license_state'
    ]
```

### Business Rules

1. **Email Uniqueness**: Business email must be unique across entire system
2. **License Format**: Validated per state that issued the license
3. **License Duplicates**: System checks for duplicate license numbers
4. **Birth Date**: Cannot be in the future
5. **Association IDs**: Must be active associations (4 digits)
6. **Office IDs**: Must be active offices
7. **Designated REALTOR Flag**: Auto-calculated if member is Office Contact DR or Manager

---

## Next Steps for Implementation

1. ✅ **Update SQLAlchemy Models** - Use exact field types and lengths from schema
2. ✅ **Create Email/Phone Tables** - Separate tables, not embedded
3. ✅ **Implement Conditional Validation** - Based on Member Type
4. ✅ **Add Access Control** - Use Access codes for authorization
5. ✅ **Update Data Generators** - Generate data for new table structures
6. ✅ **Update API Responses** - Denormalize email/phone for GET responses
