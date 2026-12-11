# DSAN 6000 Final Presentation: speaker notes

## 1. Making Sense of Differences in Medication Requests  (~34 s)

[Jeremy] Hi, I'm Jeremy, and this is Tianyu. Hospitals store medical records in a standard format called FHIR. Our goal was to build a reusable Spark pipeline that takes those records and answers questions like: why do some visits get more medications than others? We tested it on one question. And here's a fun fact from our data: men get about 60% more medication requests per visit than women. Are doctors treating men differently? (pause) Spoiler: not really.

## 2. Is a higher request count about the visit, or about the patient?  (~33 s)

[Jeremy] The problem is that a raw average mixes two things: what kind of visit it was, and who walked in the door. It's like comparing two restaurants. One has higher bills, but maybe it just gets more big groups. You need to compare the same kind of table. So our pipeline counts requests per visit, including zeros, compares raw averages, then gives every group the same age, sex and era mix, and sees what's left.

## 3. Synthetic FHIR records, flattened to one row per visit  (~26 s)

[Jeremy] For testing, we used synthetic FHIR data: 109 patients and about 4,500 visits. It's fake, but it's in the same format as real hospital exports. Sixty percent of visits have no requests, and we kept them. We wanted to compare hospitals, but only 3 of 144 providers see ten or more patients. So we compared visit types instead.

## 4. Same PySpark code from 11 MB to 11 GB  (~88 s)

[Jeremy] A real hospital has far more data than our 11 megabytes. So we copied it a thousand times, to 11 gigabytes. That's bigger than the memory of any one machine in our cluster, so the work has to be split up. We ran it on AWS with one master and three workers. Look at the left chart. (sweep left to right) The data grew a thousand times, but the runtime only grew about three and a half times. At small sizes, most of the time is just starting Spark. Our first version was slow for a simple reason: it read the same JSON again and again, about four times in total. Spark was even scanning all the data just to guess its structure. So we gave it a fixed schema, parsed the JSON once and kept it in memory. Data read from storage dropped from 50 gigabytes to 13, and the biggest run went from 309 seconds to 186. (point at the last pair of bars) On the right: more cores help, from 265 seconds on two cores to 186 on six. And we checked the output row by row: identical. So the pipeline scales. Now Tianyu will show what it found.

## 5. Negative binomial, adjusted for age, sex and era  (~27 s)

[Tianyu] Thanks, Jeremy. Our data has lots of zeros and a few big counts, too spread out for Poisson, so we used a negative binomial model. One patient can have over a hundred visits, so we group visits by patient. The key idea is the adjusted mean: what if every group had the same age, sex and era mix? Same kind of table.

## 6. Some gaps vanish once patients are made comparable  (~26 s)

[Tianyu] So, remember the gender gap? Grey is raw, blue is adjusted. Men get 0.38 more requests per visit. After adjustment: (pause) 0.02. Basically gone. Partly because women have all the prenatal visits, which rarely include prescriptions. Visit type, age and era explain the rest. Time is different: the drop after 2010 shrinks by about half, but it's still there.

## 7. Visit-type differences are mostly real  (~14 s)

[Tianyu] Visit types are different. Check-ups get far more requests than problem visits, and 80% of that gap survives adjustment. Inpatient is too small to read. So why do check-ups get so many?

## 8. Check-ups renew; problem visits start new drugs  (~27 s)

[Tianyu] We looked at what is prescribed. At check-ups, 97% of requests renew a drug the patient already had, like blood pressure pills. At problem and emergency visits, most drugs are new. And the strongest test: comparing visits of the same patient, a problem visit still gets less than half the requests of a check-up. So it's the visit, not the patient.

## 9. The conclusions hold up  (~13 s)

[Tianyu] Our checks hold up: dropping emergency visits changes nothing, the model predicts unseen patients well, and Spark MLlib gives the same answer on four and a half million visits.

## 10. Raw gaps mix up the visit and the patient. Adjust before you compare.  (~27 s)

[Tianyu] Our takeaway: before you compare averages, compare the same kind of patients. The gender gap disappeared, the time trend halved, and visit type really matters, even within the same person. This was synthetic data, so it tests the method, not real hospitals. The next step is to run the same pipeline on a real FHIR export, and finally compare hospitals. Thank you!
