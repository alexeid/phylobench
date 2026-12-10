#!/bin/bash -e
#SBATCH --job-name=pb-shank-legacy
#SBATCH --account=uoa04958
#SBATCH --cpus-per-task=1
#SBATCH --mem=2G
#SBATCH --output=slurm-%x-%A_%a.out
# usage: sbatch --array=SEEDS --time=T chain.sl CHAINLENGTH LOGEVERY
module purge
module load beagle-lib/4.0.0-GCC-11.3.0
module load Java/25.0.3
java -version 2>&1 | head -1
cd "$SLURM_SUBMIT_DIR"
SEED=$SLURM_ARRAY_TASK_ID
BEAGLE_DIR=$(dirname "$(find "$EBROOTBEAGLEMINLIB" -name 'libhmsbeagle-jni.so' | head -1)")
echo "node $(hostname), cpu $(lscpu | grep 'Model name' | sed 's/.*: *//'), beagle dir $BEAGLE_DIR"
java -Djava.library.path="$BEAGLE_DIR" --enable-native-access=beagle --module-path lib -DBEAST_PACKAGE_PATH="$PWD/pkgs" \
  -m beast.base/beast.base.minimal.BeastMain -threads 1 -seed $SEED -overwrite -statefile mix_avmn.$SEED.state \
  -D "chainLength=$1,filebase=mix_avmn.$SEED,logEvery=$2" -DF "$PWD/shank.json" mix_avmn.xml > mix_avmn.$SEED.out 2>&1
