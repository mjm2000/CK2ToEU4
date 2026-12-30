#include "ModOverride.h"

std::string mappers::findModOverride(const Mods& mods)
{
	std::string found;
	for (const auto& mod: mods)
	{
		if (mod.name == "Tianxia: Silk Road Expansion" || mod.name == "Tianxia")
			return "Tianxia";
		// CK2Plus is built on CleanSlate. Its all-in-one version, "CK2Plus AIO", contains it.
		if (mod.name == "CleanSlate" || mod.name.starts_with("CK2Plus"))
			found = "CleanSlate";
	}
	return found;
}
