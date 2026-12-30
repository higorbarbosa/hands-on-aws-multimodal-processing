# Hands-on | Multimodal processing with Amazon Transcribe, Amazon Textract and Amazon Bedrock

[Português (Brasil)](README.pt-BR.md) · **MediaPilot** · AIP-C01 · Skill 1.3.2

A recording tells us what a customer reported. A photo shows what the camera captured. When an AI assistant combines them into a single paragraph, it can become surprisingly hard to tell which source supports each statement.

We'll follow four files through AWS and inspect the evidence before reading the summary. Along the way, you'll see why even a fluent answer that quotes both sources correctly can reach the wrong conclusion.

## Meet MediaPilot

MediaPilot is a practice workflow for an insurance claims analyst. A driver called about a dented bumper and sent a photo and a repair estimate. The insurer has a separate CSV with the policy details. Should the analyst ask for another photo before reviewing the estimate?

[Open the photo](samples/vehicle-damage.png) and [listen to the first call](samples/customer-call.mp3). The driver says “traseira” (rear). In the [second recording](samples/conflict.mp3) the driver says “dianteira” (front). Keep the same photo. All media are synthetic, including the two Brazilian Portuguese voices. No claim is approved and no payment is calculated.

## Architecture and evidence flow

![One execution reads a case and saves a report for human review.](architecture/1-en.png)

*One execution reads a case and saves a report for human review.*

1. S3 holds the source files under `incoming/`.
2. You start a Standard execution manually. Uploading a file alone doesn't start it.
3. Step Functions invokes the same Lambda function with a different action for each source.
4. Once all branches return, the function receives their outputs together. In the second version it compares the two locations.
5. Amazon Nova Lite drafts a note through the Bedrock Converse API.
6. Lambda writes JSON under `curated/`. Each transcription job gives its report a unique filename.

<details>
<summary>Mermaid · MediaPilot</summary>

```mermaid
flowchart LR
  A[Analyst] --> F[Step Functions Standard]
  F --> P{Parallel}
  P --> T[Lambda + Transcribe]
  P --> X[Lambda + Textract]
  P --> N[Lambda + Nova Lite]
  P --> C[Lambda + CSV]
  S[S3 incoming] --> T & X & N & C
  T --> W[Wait / Poll]
  W --> R[Review]
  X & N & C --> R
  R --> L[Lambda + Nova Lite] --> O[S3 curated]
```
</details>

## Prerequisites

- [ ] Sign in to the [AWS console](https://console.aws.amazon.com/) with a sandbox identity. Select **US East (N. Virginia)**. Allow 45–75 minutes. Use only the included files.
- [ ] Check CloudShell access, IAM setup below and access to `us.amazon.nova-lite-v1:0` in Bedrock. The US profile may process requests in other US regions. Stop if your organization does not allow this.
- [ ] Use a sandbox where the names below are available. The browser terminal includes Git, AWS CLI and Python. The optional image comparison installs Pillow inside the clone.

**Budget.** Estimate US$0.20–1 for six short runs in us-east-1 (December 30, 2026), excluding taxes and credits. Six calls of about 24 seconds each, five single-page PDF requests including the blank page, two extra PDF tests, 12 model calls in the workflow and three image tests. Check [Transcribe](https://aws.amazon.com/transcribe/pricing/), [Textract](https://aws.amazon.com/textract/pricing/), [Bedrock](https://aws.amazon.com/bedrock/pricing/) and [Step Functions](https://aws.amazon.com/step-functions/pricing/). S3 and logs can continue to incur storage charges.

## Explore the project

📂 `hands-on-aws-multimodal-processing/`

- 📄 [samples/policy.csv](samples/policy.csv) · four primary files plus a second call and a blank PDF in `samples/`.
- 📄 [code/create.sh](code/create.sh) · packages the [first function](code/baseline/lambda_function.py) and deploys the [workflow](code/workflow.json).
- 📄 [code/update.sh](code/update.sh) · switches to the [revised function](code/lambda_function.py).
- 📄 [code/results.py](code/results.py) · reads the revised reports from S3.

☁️ Start with the IAM roles and a private bucket. Cloning downloads files. Running the tests starts billable processing.

## What will you create?

| Type | Name | Purpose |
|---|---|---|
| IAM role | MediaPilotWorker | Lambda reads S3, invokes AI services and saves results. |
| IAM role | MediaPilotFlow | Step Functions can invoke this Lambda. |
| IAM group + policy | MediaPilotOperators + MediaPilotConsole | Operator access for the sandbox. |
| Amazon S3 | mediapilot-… | Private inputs, transcripts and reports. |
| AWS Lambda | MediaPilot | One Python 3.13 function for all actions. |
| CloudWatch Logs | /aws/lambda/MediaPilot | Function logs with one day of retention. |
| Step Functions | MediaPilot | Standard state machine with a six-minute timeout. |
| Amazon Transcribe | mediapilot-… | One batch job per execution. Textract and Bedrock are called on demand. |

## Walkthrough

### 1. Prepare access and a private bucket

Choose a unique lowercase bucket name beginning with `mediapilot-` and at least six more letters or digits. Use that same name everywhere. If an administrator has already prepared the roles, confirm their bucket permissions before reusing them.

**Administrator only, once per sandbox.** Review [iam_setup.py](code/iam_setup.py) and the [access notes](code/README.md). In CloudShell replace both examples below. The script creates two roles and adds the specified existing IAM user to a new group. It does not grant general IAM administration. For a federated login, have the administrator map the policy to your permission set instead.

```bash
curl -fsSLo mp-roles.py https://raw.githubusercontent.com/higorbarbosa/hands-on-aws-multimodal-processing/main/code/iam_setup.py
cat mp-roles.py
python3 mp-roles.py mediapilot-your-suffix YOUR_LAB_USER
```

As the learner, open **CloudShell** in the top bar. Verify the two roles and the region. A role is the identity a service assumes while working on your behalf.

```bash
export AWS_DEFAULT_REGION=us-east-1 AWS_REGION=us-east-1 AWS_PAGER=""
export B=mediapilot-your-suffix
for r in Worker Flow; do aws iam get-role --role-name MediaPilot$r --query Role.RoleName; done
aws transcribe list-transcription-jobs --query 'length(TranscriptionJobSummaries)'
```

![Both role names should appear. The last number counts previous transcription jobs.](images/infra-console-01.png)

*Both role names should appear. The last number counts previous transcription jobs.*

Open **S3 → General purpose buckets → Create bucket**. Select **General purpose → Global namespace**. Type the name you chose. Leave ACLs disabled so policies control access.

![Global namespace uses the exact bucket name specified in the roles.](images/infra-create-02.png)

*Global namespace uses the exact bucket name specified in the roles.*

Keep **Block all public access** checked. Leave versioning disabled for this disposable bucket. Every report will have a new key and the cleanup script expects no old versions.

![Public access remains blocked for the recordings and documents.](images/infra-create-03.png)

*Public access remains blocked for the recordings and documents.*

Select **SSE-S3** and choose **Create bucket**. In our run, creation succeeded but the console couldn't reapply the default encryption setting. Verify it directly before uploading.

![With SSE-S3, Amazon S3 manages the encryption keys.](images/infra-console-04.png)

*With SSE-S3, Amazon S3 manages the encryption keys.*

### 2. Inspect the files before uploading

Return to CloudShell in the same region. If you opened another session, export B and the region again. Check for **AES256** and four **true** values. Stop if they differ.

```bash
echo "$B"
aws s3api get-bucket-encryption --bucket "$B"
aws s3api get-public-access-block --bucket "$B"
```

Download the lab in your home directory. From here on, run commands from the repository root.

```bash
cd ~
git clone --depth 1 https://github.com/higorbarbosa/hands-on-aws-multimodal-processing.git
cd hands-on-aws-multimodal-processing
ls -lh samples
ls code
```

![Look for two MP3s, two PDFs, a PNG and a CSV. The final repository also includes the revised scripts.](images/infra-create-05.png)

*Look for two MP3s, two PDFs, a PNG and a CSV. The final repository also includes the revised scripts.*

Open the [estimate](samples/repair-estimate.pdf). The bumper costs BRL 3,200 and paint costs BRL 1,600. The policy's BRL 1,500 deductible is a different field. Upload only the samples.

```bash
aws s3 cp samples/ "s3://$B/incoming/" --recursive
aws s3 ls "s3://$B/incoming/"
cat samples/policy.csv
```

![Check the bucket settings, file sizes and deductible together.](images/infra-create-06.png)

*Check the bucket settings, file sizes and deductible together.*

In **S3 → your bucket → Objects → incoming/**, check the spelling. The worker looks for these exact keys.

![The missing-document test will deliberately request a seventh file that does not exist.](images/infra-create-07.png)

*The missing-document test will deliberately request a seventh file that does not exist.*

### 3. Create and inspect the Lambda function

Read [create.sh](code/create.sh). We'll use CloudShell for packaging and deployment so the Python file and the state machine match the guide. There is no CloudFormation stack. The first command creates the log group, packages the baseline and assigns MediaPilotWorker. Run it once.

```bash
bash code/create.sh function
```

Wait for **MediaPilot active**. Open **Lambda → Functions** and search for MediaPilot.

![A single Python function handles all four inputs.](images/infra-create-08.png)

*A single Python function handles all four inputs.*

Open **Configuration → General configuration**. Each invocation gets 512 MB and up to 90 seconds. The audio job runs separately, so the function can return without waiting for the entire call.

![Check the timeout of the function separately from the workflow timeout.](images/infra-create-09.png)

*Check the timeout of the function separately from the workflow timeout.*

Under **Environment variables**, compare BUCKET with the name you entered. Do not include `s3://`.

![The same environment variable locates inputs and outputs.](images/infra-create-10.png)

*The same environment variable locates inputs and outputs.*

### 4. Test the sources separately

In CloudShell run the first test. The CSV reader converts the deductible to a number. Textract [AnalyzeDocument](https://docs.aws.amazon.com/textract/latest/dg/API_AnalyzeDocument.html) requests TABLES on a single page. We count TABLE blocks and collect LINE text. We don't reconstruct all cells.

```bash
python3 code/demo.py test policy pdf
```

![Check the extracted 4800,00 against the original PDF. One detected table does not guarantee every value is correct.](images/infra-console-11.png)

*Check the extracted 4800,00 against the original PDF. One detected table does not guarantee every value is correct.*

Now add the image. The script calls the services again. In Lambda, look for `ask` and `converse`. Nova Lite receives the image bytes and a short Portuguese instruction. You don't create a dedicated model endpoint.

```bash
python3 code/demo.py test policy pdf image
```

![The image response mentions rear damage. The original prompt used 1,701 input tokens.](images/infra-console-12.png)

*The image response mentions rear damage. The original prompt used 1,701 input tokens.*

**Optional experiment.** [compare.py](code/compare.py) uses a new instruction, identical for both sizes. It resizes the image in memory and preserves its proportions. Compare these two calls only.

```bash
python3 -m pip install --target .media-lib Pillow
export BUCKET="$B" PYTHONPATH=.media-lib
python3 code/compare.py
```

![1448 × 1086 and 640 × 480 both used 1,688 input tokens.](images/infra-console-13.png)

*1448 × 1086 and 640 × 480 both used 1,688 input tokens.*

The encoded PNG went from 2,398,602 to 504,642 bytes. Both descriptions identified the rear. This test demonstrates a smaller upload. It doesn't establish lower token cost or equivalent accuracy on other images.

### 5. Follow one case through Step Functions

Open [workflow.json](code/workflow.json). The script substitutes your function ARN for `FUNCTION_ARN` and creates a Standard workflow with the MediaPilotFlow role. It doesn't start a case.

```bash
bash code/create.sh flow
```

![Each branch uses the same worker. The audio branch also has a timer.](architecture/2-en.png)

*Each branch uses the same worker. The audio branch also has a timer.*

1. **Collect** starts four branches in parallel.
2. **Transcribe** starts a pt-BR batch job. Wait pauses for 15 seconds. Poll checks the job. Ready loops back while it is pending.
3. **Textract** checks for the estimate and extracts its text.
4. **Nova** describes only what it sees in the photo.
5. **Policy** reads the structured CSV.
6. **Review** receives the outputs in branch definition order, even if the CSV finishes first. The worker saves the result.

Open **Step Functions → State machines**. Select MediaPilot once it is Active.

![Select the Standard workflow.](images/infra-console-14.png)

*Select the Standard workflow.*

Check **Executions**. A new machine should have no history yet.

![Start the first case from the execution list.](images/infra-console-15.png)

*Start the first case from the execution list.*

Choose **Start execution**, name it `mediapilot-match` and replace the entire Input with this JSON. The name is a label. Only the JSON selects the files.

```json
{"case":"match"}
```

![Use a new execution name each time.](images/infra-console-16.png)

*Use a new execution name each time.*

Choose **Start execution**. Open **Graph view** and locate the four branches.

![The run starts without waiting for one source to finish before reading the next.](images/infra-console-17.png)

*The run starts without waiting for one source to finish before reading the next.*

Refresh until **Succeeded**. If it fails, open Events and find the first failed task. A transient Lambda service error can be retried once. Collect catches branch failures and routes them to CheckInputs.

![The green path confirms successful processing. The analyst still has to check the content.](images/infra-verify-18.png)

*The green path confirms successful processing. The analyst still has to check the content.*

Open **Execution input and output**. Find the report key and the transcript. Compare “traseira” with the photo description. In our run the transcriber also turned “seguradora” into “Sradora”. Listen to the source before relying on a critical term.

![The baseline called the sources compatible for the first recording.](images/infra-verify-19.png)

*The baseline called the sources compatible for the first recording.*

### 6. Change just the recording

Return to **MediaPilot → Start execution**. Use `mediapilot-conflict` and the input below. Before you start, predict what the report should say if it sees the same photo.

```json
{"case":"conflict"}
```

![The second name makes the two runs easy to find.](images/infra-verify-20.png)

*The second name makes the two runs easy to find.*

Start the run. The [baseline code](code/baseline/lambda_function.py) selects conflict.mp3. It does not tell the model which outcome to return.

![The same workflow runs again with a different recording.](images/infra-verify-21.png)

*The same workflow runs again with a different recording.*

Open the output. Read the reported location, the visual description and the first line of the summary separately.

![Our baseline said COMPATÍVEL even though it described front damage in the call and rear damage in the photo.](images/infra-verify-22.png)

*Our baseline said COMPATÍVEL even though it described front damage in the call and rear damage in the photo.*

Your answer may differ. If the model flags the conflict correctly, keep that result. The exercise asks whether a program can verify the decision without interpreting a paragraph.

In **Amazon Transcribe → Transcription jobs**, find the job ID from the report. The application enabled [speaker partitioning](https://docs.aws.amazon.com/transcribe/latest/dg/diarization.html) with up to two speakers.

![The two jobs correspond to the two calls.](images/infra-verify-23.png)

*The two jobs correspond to the two calls.*

Back in CloudShell, inspect the JSON even if the console cannot display its preview. The speaker numbers identify voices, not customer or agent roles.

```bash
python3 code/show.py conflict
```

![In our call, the second speaker first appears near 6.76 seconds. Replay that segment to check the location.](images/infra-verify-24.png)

*In our call, the second speaker first appears near 6.76 seconds. Replay that segment to check the location.*

### 7. Give the decision its own fields

Compare the two versions of [lambda_function.py](code/lambda_function.py). The new `side` function looks for Portuguese words for front and rear. When both or neither appear, it returns UNKNOWN. With two clear locations, the code compares them. Nova now drafts a note from the estimate and policy only.

```python
a, b = side(call["text"]), side(photo["text"])
decision = "UNKNOWN" if "UNKNOWN" in (a, b) else ("MATCH" if a == b else "CONFLICT")
```

This tiny rule is for controlled examples. “No damage to the front” still contains “front”. Negation, multiple impacts and ambiguous photos need more work. Keep human review enabled.

Run the update and wait for **MediaPilot ready**. Then use the same Start execution dialog four times with unique names and one input per run, or run the loop below once. Both routes start the same machine.

```bash
bash code/update.sh
```

| Input | What changes? |
|---|---|
| `{"case":"match"}` | Original call and photo |
| `{"case":"conflict"}` | Second recording |
| `{"case":"missing"}` | Absent estimate key |
| `{"case":"unreadable"}` | Blank one-page PDF |

```bash
for c in match conflict missing unreadable; do
  python3 code/demo.py run "$c"
done
```

![Four start times mean four accepted requests. Check their final status next.](images/infra-verify-25.png)

*Four start times mean four accepted requests. Check their final status next.*

Refresh **Executions**. The loop generates names automatically. Identify each scenario by the Input tab.

![Two baseline runs and four revised runs succeeded.](images/infra-verify-26.png)

*Two baseline runs and four revised runs succeeded.*

### 8. Inspect one branch at a time

Open the new match execution and switch from **Graph view** to **Table view**. Compare the durations of the Lambda tasks with Wait.

![The table shows which states ran while the audio job was pending.](images/infra-verify-27.png)

*The table shows which states ran while the audio job was pending.*

In the events panel select **State view**. Expand a row using the arrow next to its name.

![State view groups the technical events for each step.](images/infra-verify-28.png)

*State view groups the technical events for each step.*

Start with **Textract → State output**. Check the total separately from the two individual charges.

![The returned lines include the bumper, paint and total.](images/infra-verify-29.png)

*The returned lines include the bumper, paint and total.*

Open **Nova**. This result was generated without reading the PDF or the transcript. Look for the location in the text and the usage fields.

![The visual observation is available before summarization.](images/infra-verify-30.png)

*The visual observation is available before summarization.*

Expand **Policy**. Check the data type of `deductible_brl`. Quotes around the number would indicate a string.

![Lambda reads the deductible directly from the CSV.](images/infra-verify-31.png)

*Lambda reads the deductible directly from the CSV.*

Open the first **Poll**. In our match run the first check came too early. Your job might finish on the first attempt.

![WAIT tells Ready to loop back to the timer.](images/infra-verify-32.png)

*WAIT tells Ready to loop back to the timer.*

Now open the last Poll. Check that the transcript belongs to the current job.

![DONE and two detected speakers in our run.](images/infra-verify-33.png)

*DONE and two detected speakers in our run.*

### 9. Compare the four reports

Open **Execution input and output** for each new run. Check `reported`, `observed`, `location_check` and `document_status` before reading the note.

![match → REAR and REAR. The two sources agree about the location.](images/infra-verify-34.png)

*match → REAR and REAR. The two sources agree about the location.*

Switch to conflict. The revised version records the discrepancy independently of how Nova phrases its note.

![conflict → FRONT and REAR produce CONFLICT. Ask for clarification.](images/infra-verify-35.png)

*conflict → FRONT and REAR produce CONFLICT. Ask for clarification.*

In missing, the code looks for `absent.pdf`. It cannot find the file, so it skips Textract.

![MISSING means the analyst should request the estimate.](images/infra-verify-36.png)

*MISSING means the analyst should request the estimate.*

In unreadable, [blank.pdf](samples/blank.pdf) exists, but Textract returned no LINE blocks. This is a controlled test of an empty page, not a general detector of poor scans.

![NO_TEXT means a document arrived but provided no readable lines.](images/infra-verify-37.png)

*NO_TEXT means a document arrived but provided no readable lines.*

Run the following in CloudShell. The first command selects only the revised reports.

```bash
python3 code/results.py
python3 code/show.py unreadable
python3 code/show.py missing
```

![Read across each row. Location and document availability are independent checks.](images/infra-verify-38.png)

*Read across each row. Location and document availability are independent checks.*

The last two rows both say MATCH. Neither provides a repair total. In our run the generated note even omitted a coverage value present in the CSV. Check the source fields whenever the note disagrees.

![The timestamps still let you review both calls even when the estimate is missing or blank.](images/infra-verify-39.png)

*The timestamps still let you review both calls even when the estimate is missing or blank.*

Return to **S3 → Objects**. Each prefix serves a different purpose.

![incoming/ holds the originals, transcripts/ stores the full audio results and curated/ contains the reports.](images/infra-verify-40.png)

*incoming/ holds the originals, transcripts/ stores the full audio results and curated/ contains the reports.*

Open **curated/**. Grouping by scenario keeps the reports easy to find during a lesson.

![One prefix per scenario.](images/infra-verify-41.png)

*One prefix per scenario.*

Open **conflict/** and compare the filenames with the two job IDs.

![The revised run created another object without overwriting the baseline.](images/infra-verify-42.png)

*The revised run created another object without overwriting the baseline.*

### 10. Clean up and verify

Read [cleanup.py](code/cleanup.py). Use it only in the dedicated sandbox. Confirm the actual bucket and names. The script expects one lab in this account and region. Running it without arguments only lists resources.

```bash
echo "$B"
python3 code/cleanup.py
aws s3 ls "s3://$B/curated/" --recursive
```

![We found one bucket, one state machine, one function, one log group and six jobs.](images/infra-verify-43.png)

*We found one bucket, one state machine, one function, one log group and six jobs.*

Review the complete object list. Stop if you see unrelated files. Transcribe can leave an empty `transcripts/.write_access_check_file.temp`. The cleanup script recognizes this exact key.

```bash
aws s3 ls "s3://$B/" --recursive
```

![Six inputs, six transcripts, six reports and the zero-byte write probe.](images/infra-cleanup-44.png)

*Six inputs, six transcripts, six reports and the zero-byte write probe.*

Replace the example with the actual bucket name as a second confirmation. Wait for all runs to finish first.

```bash
python3 code/cleanup.py delete mediapilot-your-suffix
python3 code/cleanup.py
```

![All 19 objects were removed. The state machine was still being deleted during the first check.](images/infra-cleanup-45.png)

*All 19 objects were removed. The state machine was still being deleted during the first check.*

Wait a few minutes and repeat the inventory. Avoid starting another lab with these names until all counters reach zero.

```bash
python3 code/cleanup.py
for r in Worker Flow; do aws iam get-role --role-name MediaPilot$r --query Role.RoleName; done
```

![All five counters returned zero. Both reusable roles remain.](images/infra-cleanup-46.png)

*All five counters returned zero. Both reusable roles remain.*

The operator group and policy also remain. Before changing buckets update the scoped S3 permissions on the worker and operator policy. Remove unused IAM access with your administrator. In CloudShell, remove the disposable clone only if you have saved any changes elsewhere.

```bash
cd ~
rm -ri -- hands-on-aws-multimodal-processing
```

## What changes in production?

![Optional architecture. None of these extra processing stages ran in the lab.](architecture/3-en.png)

*Optional architecture. None of these extra processing stages ran in the lab.*

1. Write a manifest in S3 after all expected files arrive.
2. Filter only manifest creation events in EventBridge to avoid processing your own outputs.
3. Deduplicate by case and version before starting the work in Step Functions.
4. Route large preprocessing tasks to SageMaker Processing when they exceed Lambda's limits.
5. Use Comprehend PII detection only for supported languages and entities. For pt-BR, validate a suitable redaction method separately. Check images and audio too.
6. Store only reviewed, permitted content for retrieval. The lab's curated prefix still contains raw transcript text.

## Troubleshooting

- **AccessDenied** · Check the region, bucket, caller and role. Access to run a job and permission to list its tags in the console are separate. Check the first failed event before retrying.
- **No output** · Check the input key, the audio job status and the Lambda log group. A six-minute timeout does not necessarily stop a job already submitted to Transcribe.
- **Unexpected label** · Compare the actual words, the image description and the rule. A mistaken transcript or visual description can still propagate to the comparison.

## AIP-C01 exam tips

- Speaker labels help separate turns. Timestamps help find the original passage. Neither verifies identity.
- Choose Textract for document structure, a multimodal model for visual interpretation and a CSV parser for known columns.
- [Parallel](https://docs.aws.amazon.com/step-functions/latest/dg/state-parallel.html) joins independent branches. Wait handles the delay and Choice decides whether another check is needed.

## Summary and conclusion

The two calls changed a single fact. The first version noticed the discrepancy but still called it compatible. Separating the reported and observed locations gave the analyst an explicit reason to ask for another photo.

The missing and blank estimates raised a different question. One needs a file, the other needs a readable copy. Keeping the sources and status fields alongside the note lets a person decide what to request next.
