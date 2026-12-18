#!/usr/bin/env bash
set -Eeuo pipefail

ETC_DIR="${CONTAINER_ETC_DIR:-/etc}"
ETC_DEFAULTS_DIR="${CONTAINER_ETC_DEFAULTS_DIR:-/opt/etc-default}"
SAMBA_CONF="${SAMBA_CONF:-/etc/samba/smb.conf}"
INCLUDE_CONF="${SAMBA_INCLUDE_CONF_PATH:-/etc/samba/smb.webui.conf}"
BACKUP_DIR="${SAMBA_BACKUP_DIR:-/etc/samba/.backups}"
PID_FILE="${SAMBA_PID_FILE:-/var/run/samba/smbd.pid}"
RUN_DIR="${CONTAINER_SAMBA_RUN_DIR:-/var/run/samba}"
STORAGE_DIR="${CONTAINER_STORAGE_DIR:-/storage}"
SAMBA_STATE_DIR="${CONTAINER_SAMBA_STATE_DIR:-/var/lib/samba}"
SAMBA_CACHE_DIR="${CONTAINER_SAMBA_CACHE_DIR:-/var/cache/samba}"

seed_etc_from_defaults() {
    if [[ -f "${ETC_DIR}/passwd" ]]; then
        return
    fi

    if [[ ! -d "${ETC_DEFAULTS_DIR}" ]]; then
        echo "Error: ${ETC_DEFAULTS_DIR} is missing; cannot initialize ${ETC_DIR}." >&2
        exit 1
    fi

    mkdir -p "${ETC_DIR}"
    while IFS= read -r -d '' src; do
        name="${src##*/}"
        case "${name}" in
            samba|hosts|hostname|resolv.conf)
                continue
                ;;
        esac

        dst="${ETC_DIR}/${name}"
        if [[ -e "${dst}" || -L "${dst}" ]]; then
            # Repair missing defaults inside existing directories without overwriting state
            if [[ -d "${src}" && ! -L "${src}" && -d "${dst}" && ! -L "${dst}" ]]; then
                cp -an -- "${src}/." "${dst}/"
            fi
        else
            cp -a -- "${src}" "${dst}"
        fi
    done < <(find "${ETC_DEFAULTS_DIR}" -mindepth 1 -maxdepth 1 -print0)

    if [[ ! -f "${ETC_DIR}/passwd" ]]; then
        echo "Error: failed to initialize ${ETC_DIR}/passwd from ${ETC_DEFAULTS_DIR}." >&2
        exit 1
    fi
}

samba_conf_includes_managed_file() {
    awk -v target="${INCLUDE_CONF}" '
        {
            line = $0
            if (tolower(line) ~ /^[ \t]*include[ \t]*=/) {
                sub(/^[^=]*=/, "", line)
                sub(/^[ \t\r]+/, "", line)
                sub(/[ \t\r]+$/, "", line)
                if (line == target) {
                    found = 1
                }
            }
        }
        END { exit(found ? 0 : 1) }
    ' "${SAMBA_CONF}"
}

ensure_samba_config() {
    local config_dir
    local pid_dir
    config_dir="$(dirname "${SAMBA_CONF}")"
    pid_dir="$(dirname "${PID_FILE}")"

    mkdir -p \
        "${config_dir}" \
        "$(dirname "${INCLUDE_CONF}")" \
        "${BACKUP_DIR}" \
        "${pid_dir}" \
        "${RUN_DIR}" \
        "${STORAGE_DIR}" \
        "${SAMBA_STATE_DIR}" \
        "${SAMBA_STATE_DIR}/private" \
        "${SAMBA_CACHE_DIR}"
    touch "${INCLUDE_CONF}"

    if [[ "$(basename "${PID_FILE}")" != "smbd.pid" ]]; then
        ln -sfn "${pid_dir}/smbd.pid" "${PID_FILE}"
    fi

    if [[ ! -s "${SAMBA_CONF}" ]]; then
        cat > "${SAMBA_CONF}" <<EOF
[global]
   workgroup = WORKGROUP
   server role = standalone server
   security = user
   map to guest = Bad User
   pid directory = ${pid_dir}
   include = ${INCLUDE_CONF}
EOF
        return
    fi

    if samba_conf_includes_managed_file; then
        return
    fi

    local tmp_file="${SAMBA_CONF}.tmp.$$"
    if grep -qiE '^[[:space:]]*\[global\][[:space:]]*$' "${SAMBA_CONF}"; then
        awk -v directive="   include = ${INCLUDE_CONF}" '
            BEGIN { in_global = 0; inserted = 0 }
            /^[ \t]*\[.*\][ \t\r]*$/ {
                if (in_global && !inserted) {
                    print directive
                    inserted = 1
                }
                in_global = (tolower($0) ~ /^[ \t]*\[global\][ \t\r]*$/)
                print
                next
            }
            { print }
            END {
                if (in_global && !inserted) {
                    print directive
                }
            }
        ' "${SAMBA_CONF}" > "${tmp_file}"
    else
        {
            printf '[global]\n   include = %s\n\n' "${INCLUDE_CONF}"
            cat "${SAMBA_CONF}"
        } > "${tmp_file}"
    fi

    cat "${tmp_file}" > "${SAMBA_CONF}"
    rm -f "${tmp_file}"
}

seed_etc_from_defaults
ensure_samba_config
