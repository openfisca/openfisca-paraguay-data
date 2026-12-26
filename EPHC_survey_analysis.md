# Paraguay EPHC Survey Analysis

## Overview
The **Encuesta Permanente de Hogares Continua (EPHC)** (Permanent Continuous Household Survey) is a national survey conducted by the National Institute of Statistics (INE) of Paraguay. It collects comprehensive data on the socio-economic conditions of the population.

## Data File Location
*   **Path**: `drive-download-20260117T220600Z-3-001/3 EPHC_22-I to 25-III.xlsx`
*   **Format**: Excel (.xlsx)

## Variables
Most variables are integer codes or strings. Monetary values and weights are floats.
*Based on 2022-I data sample.*

### Identification & Geography
*   `UPM`: Primary Sampling Unit (`Int`)
*   `NVIVI`: Housing Number (`Int`)
*   `NHOGA`: Household Number (`Int`)
*   `COD_HOGAR`: Household Unique Identifier (`String`)
*   `TRIMESTRE`: Quarter (`Int`)
*   `ANIO`: Year (`Int`)
*   `Area`: Area (1=Urban, 6=Rural) (`Cat/Int`)
*   `ESTGEO`: Geographical Stratum (`Cat/Int`)
*   `FEX`: Population weight / Expansion factor (`Float`)

### Demographics (Section P)
*   `P02`: Age (`Int`)
*   `P06`: Sex (1=Male, 6=Female) (`Cat/Int`)
*   `P09`: Marital Status (`Cat/Int`)
*   `P03`: Relationship to head (`Cat/Int`)
*   `P05C`: Citizenship (`Cat/Int`)
*   `P08`: Language spoken (`Cat/Int`)
*   `añoest`: Years of schooling (`Int`)

### Employment (Section A)
*   `A02`: Worked in last 7 days (`Cat/Int`)
*   `A03`: Worked at least 1 hour (`Cat/Int`)
*   `A04`: Has job but absent (`Cat/Int`)
*   `A13REC`: Occupation Code (ISCO-08 adapted) (`Int`)
*   `A14REC`: Industry Code (ISIC Rev.4 adapted) (`Int`)
*   `A15`: Status in employment (Self-employed, Employee, etc.) (`Cat/Int`)
*   `A16`: Firm size/Employees (`Cat/Int`)
*   `HORAB`: Hours worked (`Int`)
*   `Informalidad`: Informality status (`Cat/Int`)

### Income & Values (Monetary)
*   `B01REC`: Primary Job Income (`Float`)
*   `E01HDE`: Total Household Income? (`Float`)
*   `E01JDE`: Per capita income? (`Float`)
*   `E01AIMDE`: Imputed rent? (`Float`)
*   `fex.2022`: 2022 Expansion factor (`Float`)

*(Note: `Cat/Int` denotes variables that look like integers but likely represent categorical codes with low cardinality.)*

## Data Dimensions
The dataset covers quarterly periods from 2022 to 2025. Each "quarter" (sheet) contains approximately **13,000 to 17,000 records** (rows).

**Row Counts per Quarter:**
*   **2022**: ~15,000 - 17,400 rows
*   **2023**: ~13,400 - 16,800 rows
*   **2024**: ~13,400 - 16,400 rows
*   **2025**: ~13,200 - 13,600 rows (up to Q3)

Total observations exceed **200,000 households/individuals** across all periods.

## Variable Types
Based on sampling the 2022-I dataset:

### Numeric (Continuous/Float)
Comparatively few variables are strictly continuous floats. These primarily represent monetary values and weights.
*   **Income/Monetary**: Variables ending in `DE` (e.g., `E01HDE`, `E01JDE`) often contain precise decimal values representing income, imputed rent, or transfers.
*   **Weights**: `FEX` (Factor de Expansión) and similar variables are floating-point numbers used to scale results to the national population.

### Integer / Numeric Codes
The majority of the dataset consists of integer-coded variables.
*   **Demographics**: Age (`P02`), Household Size.
*   **Counts**: Hours worked (`HORAB`), Years of education (`añoest`), Duration of unemployment.
*   **Codes**: Occupation (`A13REC`), Industry (`A14REC`) are high-cardinality integer codes.

### Categorical / Nominal
Most survey questions are categorical, coded as small integers (e.g., 1=Yes, 6=No).
*   **Binary/Boolean**: Sex (`P06`), Employment Status flags.
*   **Categorical**: Marital Status (`P09`), Region (`ESTGEO`), Educational Level.
*   **Identifiers**: `UPM`, `NVIVI`, `COD_HOGAR` serve as structural keys.
