/*
===========================================================================
Daemon BSD Source Code
Copyright (c) 2013-2016, Daemon Developers
All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:
    * Redistributions of source code must retain the above copyright
      notice, this list of conditions and the following disclaimer.
    * Redistributions in binary form must reproduce the above copyright
      notice, this list of conditions and the following disclaimer in the
      documentation and/or other materials provided with the distribution.
    * Neither the name of the Daemon developers nor the
      names of its contributors may be used to endorse or promote products
      derived from this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND
ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED
WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL DAEMON DEVELOPERS BE LIABLE FOR ANY
DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES
(INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES;
LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND
ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
(INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS
SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
===========================================================================
*/

#include "engine/qcommon/q_shared.h"
#include "common/IPC/CommonSyscalls.h"
#include "shared/VMMain.h"
#include "common/Command.h"
#include <unordered_set>
#include "bg_qsharedcompat.h"
#include "bg_public.h"

// In the QVMs are used registered through vmCvar_t which contains a copy of the values of the cvar
// each frame will call Cvar_Update for each cvar. Previously the cvar system would use a modification
// count in both the engine cvar and the vmcvar to update the latter lazily. However we cannot afford
// that many roundtrips anymore.
// The following code registers a special CvarProxy for each vmCvar_t and will cache the new value.
// That way we are able to update vmcvars lazily without roundtrips. See qcommon/cmd.cpp for the
// legacy implementation.

// set when an archived cvar changes, until VMCvar_WriteArchive writes the archive
static bool archiveChanged = false;

class VMCvarProxy : public Cvar::CvarProxy {
    public:
        VMCvarProxy(Str::StringRef name, int flags, Str::StringRef defaultValue, bool latched, bool shared, bool archived)
        : Cvar::CvarProxy(name, flags, defaultValue), modificationCount(0), value(defaultValue), latched(latched),
          shared(shared), archived(archived), defaultValue(defaultValue) {
            // a shared cvar that exists already keeps its owner, and only gets the flags
            if (!shared || !Cvar::AddFlags(name, flags)) {
                Register("");
            }
        }

        Cvar::OnValueChangedResult OnValueChanged(Str::StringRef newValue) override {
            if (archived && newValue != value) {
                archiveChanged = true;
            }
            value = newValue;
            modificationCount++;
            return Cvar::OnValueChangedResult{true, ""};
        }

        const std::string& Name() const {
            return name;
        }

        void Update(vmCvar_t* cvar) {
            if (shared) {
                // ask the engine: Cvar::GetValue answers from this module's cache
                std::string current;
                VM::SendMsg<VM::GetCvarMsg>(name, current);
                if (current != value) {
                    OnValueChanged(current);
                }
            }
            if (cvar->modificationCount == modificationCount) {
                return;
            }
            // a latched cvar keeps the value it had at registration
            if (latched && cvar->modificationCount != -1) {
                return;
            }

            Q_strncpyz(cvar->string, value.c_str(), MAX_CVAR_VALUE_STRING);

            if (not Str::ToFloat(value, cvar->value)) {
                cvar->value = 0.0;
            }
            if (not Str::ParseInt(cvar->integer, value)) {
                bool bol;
                if (Cvar::ParseCvarValue(value, bol)) {
                   cvar->integer = bol;
                } else {
                  cvar->integer = 0;
                }
            }

            cvar->modificationCount = modificationCount;
        }

        int modificationCount;
        std::string value;
        bool latched;
        bool shared;
        bool archived;
        std::string defaultValue;
};

std::vector<VMCvarProxy*> vmCvarProxies;

static void UpdateVMCvar(vmCvar_t* cvar) {
    vmCvarProxies[cvar->handle]->Update(cvar);
}

void trap_Cvar_Register(vmCvar_t *cvar, const char *varName, const char *value, int flags) {
    bool latched = flags & GAMELOGIC_CVAR_LATCH;
    bool shared = flags & GAMELOGIC_CVAR_SHARED;
    bool archived = flags & GAMELOGIC_CVAR_ARCHIVE;
    flags &= ~(GAMELOGIC_CVAR_LATCH | GAMELOGIC_CVAR_SHARED | GAMELOGIC_CVAR_ARCHIVE);
    vmCvarProxies.push_back(new VMCvarProxy(varName, flags, value, latched, shared, archived));

    if (!cvar) {
        return;
    }

    cvar->modificationCount = -1;
    cvar->handle = vmCvarProxies.size() - 1;
    UpdateVMCvar(cvar);
}

void trap_Cvar_Update(vmCvar_t *cvar) {
    UpdateVMCvar(cvar);
}

bool VMCvar_IsRegistered(const char *name) {
    for (const VMCvarProxy* proxy : vmCvarProxies) {
        if (!Q_stricmp(proxy->Name().c_str(), name)) {
            return true;
        }
    }
    return false;
}

// The archive is a config file in <homepath>/game with a line "set <name> <value>" for each
// archived cvar that is not at its default value. Reading it sets only the cvars that are
// still at their default value, so that a value from the command line wins.
void VMCvar_ReadArchive(const char *file) {
    fileHandle_t f;
    int len = trap_FS_FOpenFile(file, &f, fsMode_t::FS_READ);
    if (len < 0) {
        return;
    }
    std::string text(len, '\0');
    trap_FS_Read(&text[0], len, f);
    trap_FS_FCloseFile(f);

    size_t start = 0;
    while (start < text.size()) {
        size_t end = text.find('\n', start);
        if (end == std::string::npos) {
            end = text.size();
        }
        Cmd::Args args(text.substr(start, end - start));
        start = end + 1;
        if (args.Argc() != 3 || args.Argv(0) != "set") {
            continue;
        }
        for (const VMCvarProxy *proxy : vmCvarProxies) {
            if (proxy->archived && proxy->Name() == args.Argv(1)) {
                if (proxy->value == proxy->defaultValue) {
                    Cvar::SetValue(args.Argv(1), args.Argv(2));
                }
                break;
            }
        }
    }
    archiveChanged = false;
}

void VMCvar_WriteArchive(const char *file) {
    if (!archiveChanged) {
        return;
    }
    archiveChanged = false;

    // the cgame and the UI can register the same cvar, and the first proxy has its value
    std::string text = "// Smokin' Guns settings, written by the game\n";
    std::unordered_set<std::string> written;
    for (const VMCvarProxy *proxy : vmCvarProxies) {
        if (!proxy->archived || !written.insert(proxy->Name()).second) {
            continue;
        }
        if (proxy->value != proxy->defaultValue) {
            text += "set " + proxy->Name() + " " + Cmd::Escape(proxy->value) + "\n";
        }
    }

    fileHandle_t f;
    if (trap_FS_FOpenFile(file, &f, fsMode_t::FS_WRITE) < 0) {
        Log::Warn("could not write %s, the settings will not survive a restart", file);
        return;
    }
    trap_FS_Write(text.data(), text.size(), f);
    trap_FS_FCloseFile(f);
}
