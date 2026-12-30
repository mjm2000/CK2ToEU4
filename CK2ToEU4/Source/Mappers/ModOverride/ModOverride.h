#ifndef MOD_OVERRIDE_H
#define MOD_OVERRIDE_H
#include "ModLoader/ModLoader.h"
#include <string>

namespace mappers
{
// The folder in configurables with the mappings for a mod that changes the map or the cultures of CK2, or nothing.
[[nodiscard]] std::string findModOverride(const Mods& mods);
} // namespace mappers

#endif // MOD_OVERRIDE_H
