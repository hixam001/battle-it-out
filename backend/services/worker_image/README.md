# Local worker VM

Build the worker as a Linux x86_64 QEMU image. The guest runs the existing
per-team bubblewrap sandbox with the standard Ubuntu kernel controls. The
builder needs Git, curl, xorriso, QEMU and access to `/dev/kvm`. Run it from a
checkout at the source revision you want to package.

```bash
backend/services/worker_image/build.sh /absolute/path/to/new-output
```

Pass a local copy of `ubuntu-26.04-server-cloudimg-amd64.img` as the second
argument to reuse the download. The builder verifies the same release digest
either way and installs OS packages from the pinned Ubuntu archive snapshot.
It uses the execution lock for CPython and the Python engine package, the web
dependency lock for psycopg, and the Gradle wrapper for the distribution
digest. [Ubuntu release images](https://cloud-images.ubuntu.com/releases/resolute/release-20261129/), [Ubuntu archive snapshots](https://snapshot.ubuntu.com/)

The output is a standalone `worker.qcow2` with its SHA-256, source commit and
build console log. A failed build retains the console log for inspection.
Verify the digest before booting. Create a writable overlay for each
rehearsal to keep the base image intact.

```bash
cd /absolute/path/to/new-output
sha256sum -c worker.qcow2.sha256
qemu-img create -f qcow2 -F qcow2 -b "$PWD/worker.qcow2" rehearsal.qcow2
```

Use a fresh cloud-init seed to configure guest access and attach the overlay
as the VM disk. The image has the `bio` service account and application under
`/opt/battle-it-out`. Any credentials, service configuration and private
state belong to the rehearsal or deployment. [Cloud-init QEMU setup](https://docs.cloud-init.io/en/latest/howto/launch_qemu.html)

## Provision and check the engine in the running guest

The Java engine is provisioned into the private Gradle cache after boot, as
the `bio` account. Run these commands under that account with its own home
directory. Use the absolute JAR path printed at the end as `engine_jar` in
the [service configuration](../config.example.json) for this guest.

```bash
cd /opt/battle-it-out
engine_path_file=$(mktemp)
backend/battlecode26-scaffold/gradlew -p backend/battlecode26-scaffold \
  --init-script "$PWD/backend/services/resolve-engine-runtime.gradle" \
  -PbioEnginePathFile="$engine_path_file" resolveEngineRuntime
cat "$engine_path_file"
rm -- "$engine_path_file"
```

Use the normal worker preflight to verify the JAR digest, maps, interpreter
and sandbox. With PostgreSQL configured, it also checks the service stores.
The disposable service lifecycle exercises the worker, replay collection
and archive with the verified engine. [Service commands](../README.md)

```bash
backend/.venvs/py3.15/bin/python -m backend.services.runner \
  --config /absolute/path/to/services.json check-worker
backend/.venvs/py3.15/bin/python backend/run_tests.py \
  backend.services --integration --require-no-skips
```
