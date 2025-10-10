[![Review Assignment Due Date](https://classroom.github.com/assets/deadline-readme-button-22041afd0340ce965d47ae6ef1cefeee28c7c493a6346c4f15d667ab976d596c.svg)](https://classroom.github.com/a/IzgqG4t0)
[![Open in Visual Studio Code](https://classroom.github.com/assets/open-in-vscode-2e0aaae1b6195c2367325f4f02e2d04e9abb55f0b24a779b69b11b9e10269abc.svg)](https://classroom.github.com/online_ide?assignment_repo_id=20618307&assignment_repo_type=AssignmentRepo)

![Streamlit](https://user-images.githubusercontent.com/7164864/217935870-c0bc60a3-6fc0-4047-b011-7b4c59488c91.png) View our live Streamlit app [here](https://alz-project-webapp-302284986471.europe-west1.run.app/)

# Group Assignment: Data Collection and Automation

## Project Description

This repository contains the work for **Group Project** of the course *Data Acquisition*.  
Alzheimer’s disease is the most common cause of dementia, affecting over 6 million Americans.  
This project investigates how **social determinants of health (SDOH)** such as education, income, poverty, insurance, and rurality along with healthcare access factors, influence state-level Alzheimer’s prevalence and mortality.

## Group Members

- Sai Sri Maddirala
- Vu Chu-Le 
- Nanda Kumar Gunalan
- Jianing(Ari) Li

**Central Research Questions:**

1. Can Alzheimer’s prevalence and mortality be predicted using a combination of demographic, socioeconomic, and healthcare access indicators?
2. Which SDOH factors are most strongly associated with higher Alzheimer’s burden?
3. How does access to memory care clinics and support programs modify Alzheimer’s burden across states?

## Data Sources and Integration Goal

We integrate three types of data into a single state-level dataset:

1. **CDC Healthy Aging Data (File-based)** : Alzheimer’s proxies such as subjective cognitive decline and caregiver prevalence.  
2. **CDC NCHS Alzheimer’s Mortality (Scraped)** : Age-adjusted mortality rates by state.  
3. **U.S. Census Bureau ACS API (API-based)** : Demographic and socioeconomic predictors (poverty, income, uninsured, education, %65+).  
4. **Alzheimer’s Association State Programs (Scraped)** : Access to caregiver support groups and education programs.  

**Integration Goal:**  
Merge all datasets on state name/FIPS code to create a unified table that links Alzheimer’s burden (prevalence & mortality) with social predictors and healthcare access.

---

## Data Sources and Processing

### 1. CDC Alzheimer’s & Healthy Aging Data

- Source: [CDC Healthy Aging Portal](https://data.cdc.gov/Healthy-Aging/Alzheimer-s-Disease-and-Healthy-Aging-Data/hfr9-rurv)  
- Processing: Filter for state-level data, select indicators such as *subjective cognitive decline* and *caregiver prevalence*, keep most recent year.

### 2. CDC NCHS Alzheimer’s Mortality (Scraped)

- Source: [Alzheimer's Mortality](https://www.census.gov/data/developers/data-sets/acs-5year.html](https://www.cdc.gov/nchs/state-stats/deaths/alzheimers.html ) 
- Processing: Considered the latest data of year 2023 .


### 3. U.S. Census Bureau ACS API

- Source: [ACS 5-Year API](https://www.census.gov/data/developers/data-sets/acs-5year.html)  
- Processing: Query for variables: %65+, median income, poverty rate, uninsured rate, % high school or less. Export as tidy CSV.
  

### 4. Alzheimer’s Association Programs

- Source: [Alzheimer’s Association Chapters Finder](https://www.alz.org/local_resources/find_your_local_chapter)  
- Processing: Scrape chapter pages for counts of support groups and education programs; aggregate totals per state.

---

## Setup Instructions (Local)

1. Clone the repository:

   ```bash
   git clone https://github.com/msds-dwoodbridge/group-assignment-1-data-collection-and-automation-group_6.git
   cd group-assignment-1-data-collection-and-automation-group_6
   ```

2. Build and run the docker container:

    ```bash
    docker compose build
    docker compose up
    ```

3. Access the your local streamlit webapp at [http://localhost:80](http://localhost:80). Visiting the webpage for the first time triggers the api server to scrape and process data files (takes about 10 mins).

## Setup Notes For GCP Cloud Run:

1. When deploying the api-server container using Cloud Run, create two volumes `data_raw` and `data_clean`, and mount them to path `/api-server/data_raw` and `api-server/data_clean`.

2. If using Cloud Scheduler to send calls to the api-server, the jobs might show up as failed even though the api-server does get the call and is still processing due to job deadline.
