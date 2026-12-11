# DSAN 6000 Final Presentation: speaker notes

## 1. Making Sense of Differences in Medication Requests  (~14 s)

Hi, we’re Jeremy and Tianyu. When one group of visits gets more medication requests than another, how much of that gap is real, and how much is just who the patients are?

## 2. Is a higher request count about the visit, or about the patient?  (~21 s)

A raw gap mixes two things: what kind of visit it was and who the patient was. Our plan: measure the raw gap, then hold the patient mix fixed with a count model and see what remains. Gaps can shrink, stay, or even flip; we report whichever happens.

## 3. Synthetic FHIR records, flattened to one row per visit  (~24 s)

The course extract is small: 109 synthetic patients. We kept zero-request visits, which are 60 percent of the data. Our proposal wanted a hospital comparison, but EDA showed only three providers see ten or more patients, so a hospital effect would just be a patient effect. We switched to visit types, as the proposal allowed.

## 4. Same PySpark code from 11 MB to 11 GB  (~31 s)

The pipeline is PySpark: read the FHIR JSON from S3, flatten it, count requests per visit, write Parquet. On the original data it matches our pandas version exactly. To test scale we made copies up to a thousand times, 11 gigabytes, on a three-worker cluster. Our first version read the JSON four times; giving Spark the schema and parsing once cut the biggest run from 309 to 186 seconds, with identical output.

## 5. Negative binomial, adjusted for age, sex and era  (~25 s)

Poisson assumes variance equals the mean; ours is half again bigger, so we use negative binomial. One patient has many visits, so standard errors are clustered by patient. The adjusted mean asks: if every visit had the same age, sex and era mix, what would each group average? Confidence intervals come from resampling whole patients 500 times.

## 6. Some gaps vanish once patients are made comparable  (~31 s)

This chart is the heart of the project. Grey is the raw gap, blue the gap after adjustment. Men seem to get 0.38 more requests per visit, but once visit type, age and era are equal the gap is close to zero. Women’s prenatal visits explain part of it; visit type, age and era together explain the rest. The drop after 2010 shrinks by almost half but stays clearly above zero.

## 7. Visit-type differences are mostly real  (~21 s)

Here the adjustment barely moves things. Check-ups still average far more requests than problem visits after we equalise patients; that is the visit itself, and the next slide shows why. The inpatient interval is huge because a few patients account for those visits, so we do not interpret it.

## 8. Check-ups renew; problem visits start new drugs  (~37 s)

We also looked at what is prescribed, not just how much. A renewal means the patient already had that drug at an earlier visit. At check-ups, 97 percent of requests are renewals, like blood pressure pills. At problem and emergency visits, most are new drugs. And when we compare visits of the same patient, a problem visit still gets less than half the requests of a check-up. So the visit-type gap is not about who the patient is, even things we did not measure.

## 9. The conclusions hold up  (~26 s)

Dropping emergency and inpatient visits does not change the sex or era results. On a fifth of patients held out entirely, the model predicts their average and their share of zero visits reasonably well. We also refit the model inside Spark MLlib: on four and a half million visits it gives the same answer. Small categories like inpatient stay unreliable.

## 10. Raw gaps mix up the visit and the patient. Adjust before you compare.  (~16 s)

Our lesson: a raw comparison mixes what the visit is with who the patient is, and adjusting can change the story. The data is synthetic, so this shows the method, not real hospital behavior. Thank you.
