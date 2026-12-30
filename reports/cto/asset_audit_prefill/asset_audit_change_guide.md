# Asset audit prefill: exact changes

Source: `BR_Odisha_pilot_asset_audit.xlsx`. CSV: `data/processed/assets/odisha_assets_prefill.csv`.
The original workbook and CSV are untouched. The proposed workbook applies the changes below. All original coordinates refer to the workbook you supplied, before inserting rows.

## 1. Attachment and lookup rules

Attach the existing **odisha_assets_prefill.csv** to the asset audit form. Use `odisha_assets_prefill` without `.csv` in every pulldata call. Use CSV key `assetid_key` and form value `${asset_id}`. Keep the form field named `asset_id`; the form field and CSV column do not need identical names. Keep IDs as text, not integer fields. All 1,289 IDs are unique 11-digit strings, and assetid_key equals assetid for every row.

## 2. Existing lookup calculations: replace these exact cells

| Original cell | Existing form field | Old CSV return column | New CSV return column |
|---|---|---|---|
| P10 | curr_block | block_name | block |
| P11 | curr_gp | panchayat | gram_panchayat |
| P12 | asset_type | asset_code | asset_code |
| P13 | assetname | assetname | assetname |
| P14 | asset_class | asset_class4 | asset_class4 |
| P15 | workcategory | category | category |
| P16 | image_path1 | path1 | image_path1 |
| P17 | asset_subcategory | subcategory | subcategory |
| P18 | asset_year_constructed | fy | fy |
| P19 | asset_year_uploaded | photo_date | photo_date |
| P24 | preload_latitude | lat | latitude |
| P25 | preload_longitude | lon | longitude |

Exact formulas to paste into column P:

```text
P10: pulldata('odisha_assets_prefill', 'block', 'assetid_key', ${asset_id})
P11: pulldata('odisha_assets_prefill', 'gram_panchayat', 'assetid_key', ${asset_id})
P12: pulldata('odisha_assets_prefill', 'asset_code', 'assetid_key', ${asset_id})
P13: pulldata('odisha_assets_prefill', 'assetname', 'assetid_key', ${asset_id})
P14: pulldata('odisha_assets_prefill', 'asset_class4', 'assetid_key', ${asset_id})
P15: pulldata('odisha_assets_prefill', 'category', 'assetid_key', ${asset_id})
P16: pulldata('odisha_assets_prefill', 'image_path1', 'assetid_key', ${asset_id})
P17: pulldata('odisha_assets_prefill', 'subcategory', 'assetid_key', ${asset_id})
P18: pulldata('odisha_assets_prefill', 'fy', 'assetid_key', ${asset_id})
P19: pulldata('odisha_assets_prefill', 'photo_date', 'assetid_key', ${asset_id})
P24: pulldata('odisha_assets_prefill', 'latitude', 'assetid_key', ${asset_id})
P25: pulldata('odisha_assets_prefill', 'longitude', 'assetid_key', ${asset_id})
```

The matching D-column calculation descriptions are also corrected in the proposed copy and change register.

## 3. Other replacements, with exact cell contents

### survey!I21 — asset_id

Require both an 11-digit ID and a record in the attached CSV.

Replace:
```text
regex(.,'^[0-9]{11}$')
```
With:
```text
regex(.,'^[0-9]{11}$') and pulldata('odisha_assets_prefill', 'assetid', 'assetid_key', .) != ''
```

### survey!J21 — asset_id

Explain the format and lookup checks.

Replace:
```text
This is not a 11 digit number
```
With:
```text
Enter an 11-digit asset ID that exists in the attached asset list.
```

### survey!K22 — wrong_asset_id

Replace the undefined null reference with an explicit empty-string check.

Replace:
```text
${asset_class}=null
```
With:
```text
${asset_id} != '' and ${asset_class} = ''
```

### survey!I23 — asset_id2

Compare the current re-entered response with the first ID.

Replace:
```text
(regex(.,'^[0-9]{11}$')) and (${asset_id}=${asset_id2})
```
With:
```text
regex(.,'^[0-9]{11}$') and . = ${asset_id}
```

### survey!J23 — asset_id2

Explain both length and mismatch errors.

Replace:
```text
This is not a 11 digit number
```
With:
```text
Re-enter the same 11-digit asset ID entered above.
```

### survey!D34 — prefill_asset_type

asset_code contains codes such as WC and DP, rather than descriptive asset names.

Replace:
```text
Asset type: ${asset_type}
```
With:
```text
Asset work code category: ${asset_type}
```

### survey!E34 — prefill_asset_type

Match the English code label.

Replace:
```text
परिसंपत्ति प्रकार: ${asset_type}
```
With:
```text
परिसंपत्ति कार्य श्रेणी का कोड: ${asset_type}
```

### survey!D36 — mis_note

Show identifying work code, distinct roles and accurate date labels; explain source blanks.

Replace:
```text
Asset information auto-filled from MIS/Bhuvan. Do not edit.
 The selected asset is a ${asset_type} located at block ${curr_block}, GP ${curr_gp}. ${concat_coords}
 Asset name: ${assetname}
 Asset class: ${asset_class}
 Work Category: ${workcategory}
 Asset Sub-category: ${asset_subcategory}
 Year Constructed: ${asset_year_constructed}
 Year Uploaded: ${asset_year_uploaded}
 Additional details provided above are based on the selected asset.
 
 Please locate and physically verify this asset on the ground.
```
With:
```text
Asset information prefilled from the attached MIS/Bhuvan asset list. Do not edit.
Asset ID: ${asset_id}
District: ${preload_district}; Block: ${curr_block}; GP: ${curr_gp}
Coordinates: ${concat_coords}
Asset/work name or work code: ${asset_display_name}
Work code: ${preload_workcode}
Work category code: ${asset_type}
Asset class: ${asset_class}
Work category: ${workcategory}
Asset sub-category: ${asset_subcategory}
Financial year recorded in source: ${asset_year_constructed}
Photo date recorded in source: ${asset_year_uploaded}
Asset period: ${preload_period}
Asset role: ${preload_asset_role}; GP role: ${preload_gp_role}
Blank source fields mean not supplied in the CSV. A financial year or photo date does not establish the original construction year or completion status.
Please locate and physically verify this asset on the ground.
```

### survey!E36 — mis_note

Update the Hindi label alongside English; field values remain source text.

Replace:
```text
संपत्ति की जानकारी MIS/भुवन से स्वतः भर दी गई है। कृपया इसमें कोई बदलाव न करें।
 चयनित संपत्ति एक ${asset_type} है जो ब्लॉक ${curr_block}, GP ${curr_gp} पर स्थित है। ${concat_coords}
 संपत्ति का नाम: ${assetname}
 संपत्ति का वर्ग: ${asset_class}
 कार्य श्रेणी: ${workcategory}
 संपत्ति की उपश्रेणी: ${asset_subcategory}
 निर्माण वर्ष: ${asset_year_constructed}
 अपलोड वर्ष: ${asset_year_uploaded}
 ऊपर दी गई अतिरिक्त जानकारी चयनित संपत्ति पर आधारित है।
 
 कृपया इस संपत्ति का पता लगाएं और ज़मीन पर जाकर इसकी भौतिक रूप से पुष्टि करें।
```
With:
```text
संलग्न MIS/भुवन परिसंपत्ति सूची से जानकारी पहले से भरी गई है। इसमें बदलाव न करें।
परिसंपत्ति ID: ${asset_id}
जिला: ${preload_district}; ब्लॉक: ${curr_block}; ग्राम पंचायत: ${curr_gp}
निर्देशांक: ${concat_coords}
परिसंपत्ति/कार्य का नाम या कार्य कोड: ${asset_display_name}
कार्य कोड: ${preload_workcode}
कार्य श्रेणी का कोड: ${asset_type}
परिसंपत्ति वर्ग: ${asset_class}
कार्य श्रेणी: ${workcategory}
परिसंपत्ति उपश्रेणी: ${asset_subcategory}
स्रोत में दर्ज वित्तीय वर्ष: ${asset_year_constructed}
स्रोत में दर्ज फोटो की तारीख: ${asset_year_uploaded}
परिसंपत्ति अवधि: ${preload_period}
परिसंपत्ति की भूमिका: ${preload_asset_role}; ग्राम पंचायत की भूमिका: ${preload_gp_role}
खाली विवरण CSV में उपलब्ध नहीं हैं। वित्तीय वर्ष या फोटो की तारीख से मूल निर्माण वर्ष या कार्य पूरा होने की स्थिति की पुष्टि नहीं होती।
कृपया इस परिसंपत्ति को खोजें और मौके पर जाकर इसकी पुष्टि करें।
```

### survey!D41 — asset_photo_match

Retain one primary comparison question; show supplemental links only when available.

Replace:
```text
If yes: Is the asset as depicted in the photo?
 Photo links:<a href="${image_path1}" target="_blank">Photo 1</a> 
```
With:
```text
Is the asset as depicted in the primary photo?
<a href="${image_path1}" target="_blank">Open primary photo</a>
Use the additional photo links on the preceding screens for context where available.
```

### survey!E41 — asset_photo_match

Keep the Hindi photo prompt consistent.

Replace:
```text
यदि हाँ: क्या संपत्ति फोटो में दर्शाई गई है?
 फोटो लिंक: <a href="${image_path1}" target="_blank">फोटो 1</a>
```
With:
```text
क्या परिसंपत्ति मुख्य फोटो में दिखाई गई परिसंपत्ति जैसी है?
<a href="${image_path1}" target="_blank">मुख्य फोटो खोलें</a>
जहाँ उपलब्ध हों, संदर्भ के लिए पिछली स्क्रीन पर दिए गए अतिरिक्त फोटो लिंक देखें।
```

### survey!D70 — water_asset

Use the name fallback wherever the old asset name is displayed.

Replace:
```text
Is this asset intended to store water? ${assetname}
```
With:
```text
Is this asset intended to store water? ${asset_display_name}
```

### survey!E70 — water_asset

Use the same identifying information in Hindi.

Replace:
```text
क्या इस परिसंपत्ति का उद्देश्य जल भंडारण करना है? ${assetname}
```
With:
```text
क्या इस परिसंपत्ति का उद्देश्य पानी जमा करना है? ${asset_display_name}
```

## 4. Insert the new calculation rows

**Before original row 34**, insert 10 rows in this order. These become proposed rows 34–43. Column B is type, C name, D label, P calculation. Leave other cells blank, including required and relevance.

### Proposed row 34: photo_2_older

```text
B: calculate
C: photo_2_older
D: CALC: pull photo_2_older from odisha_assets_prefill.csv
P: pulldata('odisha_assets_prefill', 'photo_2_older', 'assetid_key', ${asset_id})
```

### Proposed row 35: photo_stage1_newer

```text
B: calculate
C: photo_stage1_newer
D: CALC: pull photo_stage1_newer from odisha_assets_prefill.csv
P: pulldata('odisha_assets_prefill', 'photo_stage1_newer', 'assetid_key', ${asset_id})
```

### Proposed row 36: photo_stage2_newer

```text
B: calculate
C: photo_stage2_newer
D: CALC: pull photo_stage2_newer from odisha_assets_prefill.csv
P: pulldata('odisha_assets_prefill', 'photo_stage2_newer', 'assetid_key', ${asset_id})
```

### Proposed row 37: preload_district

```text
B: calculate
C: preload_district
D: CALC: pull district from odisha_assets_prefill.csv
P: pulldata('odisha_assets_prefill', 'district', 'assetid_key', ${asset_id})
```

### Proposed row 38: preload_workcode

```text
B: calculate
C: preload_workcode
D: CALC: pull workcode from odisha_assets_prefill.csv
P: pulldata('odisha_assets_prefill', 'workcode', 'assetid_key', ${asset_id})
```

### Proposed row 39: preload_workname

```text
B: calculate
C: preload_workname
D: CALC: pull workname from odisha_assets_prefill.csv
P: pulldata('odisha_assets_prefill', 'workname', 'assetid_key', ${asset_id})
```

### Proposed row 40: preload_period

```text
B: calculate
C: preload_period
D: CALC: pull period from odisha_assets_prefill.csv
P: pulldata('odisha_assets_prefill', 'period', 'assetid_key', ${asset_id})
```

### Proposed row 41: preload_asset_role

```text
B: calculate
C: preload_asset_role
D: CALC: pull asset_role from odisha_assets_prefill.csv
P: pulldata('odisha_assets_prefill', 'asset_role', 'assetid_key', ${asset_id})
```

### Proposed row 42: preload_gp_role

```text
B: calculate
C: preload_gp_role
D: CALC: pull gp_role from odisha_assets_prefill.csv
P: pulldata('odisha_assets_prefill', 'gp_role', 'assetid_key', ${asset_id})
```

### Proposed row 43: asset_display_name

```text
B: calculate
C: asset_display_name
D: CALC: display asset name, otherwise work name, otherwise work code
P: if(${assetname} != '', ${assetname}, if(${preload_workname} != '', ${preload_workname}, ${preload_workcode}))
```

## 5. Insert conditional links for the three additional photo columns

**Immediately before original row 41 (`asset_photo_match`)**, insert the following three note rows. After both insertions these are proposed rows 51–53, and asset_photo_match is row 54. Leave required blank: these are information screens. Each note only appears when the photo comparison question applies and its URL exists. The primary link remains in the comparison question.

### Proposed row 51: link_photo_2_older

```text
B: note
C: link_photo_2_older
D: <a href="${photo_2_older}" target="_blank">Additional photo (older asset)</a>
E: <a href="${photo_2_older}" target="_blank">अतिरिक्त फोटो (पुरानी परिसंपत्ति)</a>
K: ${asset_present_MIS} = '1' and ${photo_2_older} != ''
```

### Proposed row 52: link_photo_stage1_newer

```text
B: note
C: link_photo_stage1_newer
D: <a href="${photo_stage1_newer}" target="_blank">Stage 1 photo (newer asset)</a>
E: <a href="${photo_stage1_newer}" target="_blank">चरण 1 का फोटो (नई परिसंपत्ति)</a>
K: ${asset_present_MIS} = '1' and ${photo_stage1_newer} != ''
```

### Proposed row 53: link_photo_stage2_newer

```text
B: note
C: link_photo_stage2_newer
D: <a href="${photo_stage2_newer}" target="_blank">Stage 2 photo (newer asset)</a>
E: <a href="${photo_stage2_newer}" target="_blank">चरण 2 का फोटो (नई परिसंपत्ति)</a>
K: ${asset_present_MIS} = '1' and ${photo_stage2_newer} != ''
```

## 6. Important data findings

- 1,289 assets: 664 asset_role=main and 625 asset_role=buffer. There are 777 records in main GPs and 512 in buffer GPs. Roles differ on 641 records; never substitute gp_role for asset_role.
- 643 older assets: 632 have a second older photo and 11 have only the primary photo. All 646 newer assets have the primary photo plus stage 1 and stage 2 URLs. There are 3,213 nonblank photo URL cells in total. A populated URL does not prove that the remote image is reachable.
- assetname is blank on 659 records, including every newer asset. workname is blank on 658. One asset with no assetname has a workname; the other 658 fall back to workcode. All workcodes are populated. The fallback is for display only: raw assetname remains unchanged.
- category and subcategory are each blank on 658 records. Do not invent descriptions or infer them from class or asset code. asset_code and asset_class4 are populated on all records.
- fy is blank on 291 records. It is a financial-year source field, not proof of original construction year. photo_date is populated on every record as YYYY-MM-DD; display it as a photo date, not an upload year. Keep the old form field names for compatibility, but interpret exported values using these corrected meanings.
- found and not_found_reason are blank on all records. Do not prefill field observations from these columns or confuse not_found_reason with the form answer asset_not_found_reason.
- Keep source URLs verbatim. Do not replace them with the historical local image paths in outputs/auditor_images. Additional link labels identify source stage columns; stage meaning and photograph availability still need field verification.
- A CSV containing remote URLs provides clickable links, not offline image attachments. The proposed form preserves the existing hyperlink approach. Test image access on the actual collection device.

## 7. Remaining CSV columns: explicit disposition

The prefill changes use assetid_key as the lookup key, assetid for membership validation, and read all location, classification, description, date, role and photo columns shown above. The following allocation fields are not needed for existing questions and are not added to the proposed form. If you need them in submissions, add separate calculate fields with the following exact formulas; do not overwrite unrelated form fields.

| Optional new field name | Calculation |
|---|---|
| preload_group_no | `pulldata('odisha_assets_prefill', 'group_no', 'assetid_key', ${asset_id})` |
| preload_gp_order_in_block | `pulldata('odisha_assets_prefill', 'gp_order_in_block', 'assetid_key', ${asset_id})` |
| preload_buffer_order_block | `pulldata('odisha_assets_prefill', 'buffer_order_block', 'assetid_key', ${asset_id})` |
| preload_panchayat_id | `pulldata('odisha_assets_prefill', 'panchayat_id', 'assetid_key', ${asset_id})` |
| preload_order_in_gp | `pulldata('odisha_assets_prefill', 'order_in_gp', 'assetid_key', ${asset_id})` |
| preload_slot | `pulldata('odisha_assets_prefill', 'slot', 'assetid_key', ${asset_id})` |

## 8. Existing questionnaire issues requiring a separate decision

These are findings from the full active survey and choices review. They are not changed in the proposed prefill copy because they concern questionnaire intent.

1. **survey!K40, asset_not_found_reason:** currently `${asset_exists}='2' and ${asset_present_MIS}='2'`, but asset_present_MIS is asked only when asset_exists=1. This makes the intended not-found branch unreachable in the normal flow. If the question should apply both when no asset exists and when an existing asset is away from the MIS location, replace K40 with ` ${asset_exists} = '2' or (${asset_exists} = '1' and ${asset_present_MIS} = '2') `. If it should cover only assets that exist elsewhere, use `${asset_exists} = '1' and ${asset_present_MIS} = '2'` instead. Choose based on the intended interview flow, and recheck K42 afterward.
2. **survey!K42, asset_access:** `${asset_not_found_reason}!=2 or ${asset_present_MIS}=1` can be true when the reason is blank. If access is to be assessed only for assets whose existence has been confirmed, a candidate replacement is `${asset_exists} = '1' and (${asset_not_found_reason} != '2' or ${asset_present_MIS} = '1')`. Confirm whether an asset located elsewhere should receive access questions before changing it.
3. **survey!C20 / choices!C9:C10 and D9:D10:** asset_status choices are 1=completed and 2=completed_buffer. CSV asset_role only identifies main/buffer, not completion. Keep this question manual until its purpose is confirmed. Do not automatically equate main with completed or buffer with incomplete. The proposed note shows both CSV roles separately.
4. **survey!C37 asset_work_type:** the choices include Other (-997) but no follow-up text field is present. If Other requires an explanation, insert a text field named asset_work_type_other after this question, with `K: ${asset_work_type} = '-997'`, `M: yes`, `D: Please specify the other type of work.`, `E: कृपया कार्य का अन्य प्रकार बताएं।`.
5. **survey!C44 know_asset_creation_year, C58 individual_control, C60 mgnrega_funds_received, C67 asset_restrictions:** some answers control later questions but are not required. Confirm intended optionality; set M to yes for each question that must always be answered when relevant.
6. **survey!C69/C79/C89 groups and earlier condition fields:** water, well and plantation modules are correctly gated by confirmed existence. Several earlier questions (including asset_access, know_asset_creation_year and access_control) can still be asked when existence is unconfirmed. Confirm whether that is intended before changing their relevance.

## 9. Row translation and upload checks

| Original row | Proposed row |
|---|---|
| 2–33 | unchanged |
| 34–40 | original + 10 |
| 41–107 | original + 13 |

Apply original-cell replacements before inserting rows, or locate fields by column C rather than assuming original row numbers still apply. The Excel change register includes the proposed row for each field. No changes are needed to the choice lists or form_id for this prefill update. settings!C2 already contains a date/time version formula: ensure Excel recalculates it and SurveyCTO accepts the resulting newer version when updating a deployed form.

Local checks passed: all lookup return/key columns exist; all referenced survey fields exist; no old attachment references remain in the proposed survey; field names are unique; IDs are unique and correctly formatted; coordinates are numeric and in range. The proposed survey contains 22 pulldata expressions including the ID constraint. This is structural checking, not a SurveyCTO server compilation or device test.

Before deploying, upload the proposed XLSX and attach the exact CSV filename, then test:

- 24000139876: older asset, primary and second older photo; blank financial year.
- 24002767640: newer asset, name falls back to work code; primary, stage 1 and stage 2 photos.
- An older asset with no second photo: the extra photo screen must disappear.
- A valid-format ID absent from the CSV, a short ID, and a mismatched confirmation: validation must reject each.
- Change one valid ID to another using Back: all details and photo links must recalculate.
- Switch English/Hindi and inspect the updated labels and hyperlinks.
- Verify navigation, valid record details, and main/buffer roles on the actual collection device.

Hyperlinks have not been downloaded or checked for remote availability. Hindi replacement labels should receive the same language review as the rest of the form.

SurveyCTO references: [preload expression reference](https://github.com/surveycto/surveycto-agent-skill/blob/develop/references/expressions.md), [required notes for missing lookup values](https://www.surveycto.com/kb/failed-publishing-due-to-missing-unique-id-field/), [constraints](https://docs.surveycto.com/02-designing-forms/01-core-concepts/07.constraints.html).

Concrete older asset with only a primary photo: **24005147431**.