import{b as i}from"./more-DVpnnjOr.js";const l=e=>i("/api/claim/bill",e),c=e=>i("/api/claim/settlement",e),r=e=>i("/api/claim/audit",e,e.settlement?"claim_audit":"claim_audit_no_letter"),m=e=>i("/api/claim/pack",e),p=e=>i("/api/claim/appeal",e),u=e=>i("/api/appeal/export",e);let n=null;function _(e,t=!1){n=e?{request:e,synthetic:t}:null}function y(){return n}const a={doc_id:"a8c45d23cf55f1c0",policy_label:"Star Net Plus (parsed wording), SHAHLGP21267V022021",personal:{sum_insured:5e5,cumulative_bonus:0,deductible:0,co_pay_pct:0,claims_paid_this_year:0,continuous_since:"2021-04-01",declared_conditions:[],policy_number:"P/141100/01/2026/004521"},bill:`CITY CARE HOSPITAL - FINAL BILL (invented example)
IP No: 44521          Bill No: FB/2026/9912
Admission: 11/08/2026     Discharge: 15/08/2026

1. Room rent (Single AC)   4 days   12,500        50,000
2. Surgeon fees                                    60,000
3. OT charges                                      30,000
4. Pharmacy and medicines                          20,000
5. Lab investigations                               8,000
6. Gloves                                             500

Grand Total                                      1,68,500
Advance paid                                       40,000
`,letter:`CLAIM SETTLEMENT ADVICE (invented example)
Claim No: CL/2026/118822
Amount claimed                                   1,68,500
Deductions
1. Gloves (non payable item)                          500
2. Room rent excess over eligibility               10,000
3. Proportionate deduction                         23,600
4. Reasonable and customary deduction               3,000
5. Co-payment 10%                                  13,140
Total deductions                                   50,240
Net amount paid                                  1,18,260
`,admission:"2026-08-11",discharge:"2026-08-15",diagnosis:"Laparoscopic appendicectomy",age:42,who:{policyholder:{name:"Mehta Rohan",city:"Pune",other_insurance:!1},patient:{name:"Mehta Rohan",gender:"Male",relationship:"Self"},hospital:{name:"City Care Hospital",room_category:"Single occupancy",bill_no:"FB/2026/9912"}},held:["Hospital Main Bill","Hospital Break-up Bill","Hospital Discharge Summary","Pharmacy Bill"],today:"2026-09-05"},g={doc_id:"d6b8e0206cd1e4a6",policy_label:"Special Care Gold (parsed wording), ICU limit 2% of sum insured a day",personal:{sum_insured:5e5,cumulative_bonus:0,deductible:0,co_pay_pct:0,claims_paid_this_year:0,continuous_since:"2021-04-01",declared_conditions:[]},bill:`CITY CARE HOSPITAL - FINAL BILL (invented example)
Patient: R. Mehta          Diagnosis: Dengue fever
1. ICU charges   3 days   15,000   45,000
2. Intensivist visits   18,000
3. Pharmacy and medicines   21,500
4. Lab investigations   9,800
Total   94,300
`,admission:"2026-08-11",discharge:"2026-08-14",diagnosis:"Dengue fever",age:42};async function h(){var o,s;const e=await l({text:a.bill}),t=await c({text:a.letter});return{policy:{doc_id:a.doc_id},personal:a.personal,bill:{lines:e.lines,confirmed:!0,admission_date:a.admission,discharge_date:a.discharge,diagnosis:a.diagnosis,member_age:a.age,room_rate_per_day:((o=e.room)==null?void 0:o.rate_per_day)??null,room_days:((s=e.room)==null?void 0:s.days)??null},settlement:{...t,confirmed:!0},settlement_date:a.today,today:a.today}}export{g as E,a,c as b,r as c,m as d,p as e,h as f,y as g,u as h,l as r,_ as s};
