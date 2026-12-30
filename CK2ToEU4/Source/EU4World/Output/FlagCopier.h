#ifndef FLAG_COPIER_H
#define FLAG_COPIER_H
#include <filesystem>
#include <string>

namespace helpers
{
// CK2 reads TGA pictures with a palette, EU4 does not and shows no flag at all. This turns them into 32 bit pictures.
// Returns other pictures, and those that are broken, as they are.
[[nodiscard]] std::string withoutPalette(const std::string& tga);

// Copies a flag from CK2 or its mods, in a form that EU4 can read.
void copyFlag(const std::filesystem::path& from, const std::filesystem::path& to);
} // namespace helpers

#endif // FLAG_COPIER_H
