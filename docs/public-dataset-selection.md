# Public dataset selection and provenance

Every external source requires a recorded license/access review before download,
processing, redistribution, publication, or commercial use. Keep source data and
splits separate from the consented pilot; never copy a public subject into the
pilot's participant namespace.

## Selected sources

### Fit3D and AIFit

[Fit3D's official project page](https://fit3d.imar.ro/fit3d) describes a controlled
multi-view exercise dataset with 3D skeletons, repetition segmentation, multiple
camera views, and fixed train/test subjects. This makes it the most directly
relevant source for 3D pose, phase/rep experiments, and cross-view evaluation.
Its environment and participants are too narrow to substitute for the pilot's
device and failure coverage, and its labels are not automatically equivalent to
this project's observable form-error definitions. Access is account-gated through
the [official download page](https://fit3d.imar.ro/download); record the accepted
terms and do not redistribute files without permission.

AIFit is the method described in the
[official CVPR 2021 paper](https://openaccess.thecvf.com/content/CVPR2021/papers/Fieraru_AIFit_Automatic_3D_Human-Interpretable_Feedback_Models_for_Fitness_Training_CVPR_2021_paper.pdf),
not a second independent dataset to count beside Fit3D. Use the paper as method
and taxonomy context and treat Fit3D as the associated data source.

### M3GYM

[M3GYM's official project](https://finalyou.github.io/M3GYM/) and
[CVPR 2025 paper](https://openaccess.thecvf.com/content/CVPR2025/papers/Xu_M3GYM_A_Large-Scale_Multimodal_Multi-view_Multi-person_Pose_Dataset_for_Fitness_CVPR_2025_paper.pdf)
describe multi-person, eight-view gym capture with diverse actions, lighting,
occlusion, pose/mesh labels, and expert assessments. It is useful as a separate
difficult-domain benchmark for viewpoint, lighting, occlusion, mirrors, and
multiple people. The official access form states non-commercial academic-research
use; do not incorporate it into a commercial pipeline without separate rights.
Map its action and assessment labels explicitly instead of treating them as this
project's ground truth.

### General pose sources

- [COCO](https://cocodataset.org/) is useful for general 2D person/keypoint
  robustness and multiple-person scenes, not temporal phases, reps, or exercise
  form. Review the terms and the underlying image license before use.
- [MPII Human Pose](https://www.mpi-inf.mpg.de/departments/computer-vision-and-machine-learning/software-and-datasets/mpii-human-pose-dataset/download)
  covers many everyday activities and can support 2D pose sanity checks. Its
  official page limits image use to research/non-commercial purposes because
  image copyright is not held by the dataset authors.
- [Human3.6M](https://vision.imar.ro/human3.6m/description.php) can support general
  multi-view 3D calibration and pose checks, subject to its academic access and
  license. It is not exercise-form ground truth.
- [Human3.6M WholeBody](https://github.com/wholebody3d/wholebody3d) can add
  whole-body landmark experiments, but its images inherit Human3.6M terms.

## Required source registry

For each downloaded version, record: canonical name, source URL, access date,
dataset version/release, files and checksums, license/terms snapshot and owner,
permitted purpose, redistribution and derivative restrictions, participant and
capture summary, upstream split identity, transformations, label mapping, and
deletion/expiry requirement.

External benchmark results must be reported by source. Do not merge external
subjects into pilot train/validation/test counts, re-split an official test set
into training, or report incompatible labels as a single metric without a
documented mapping and sensitivity analysis.
