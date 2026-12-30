#ifndef START_SCREEN_H
#define START_SCREEN_H
#include <set>
#include <string>

namespace helpers
{
// The game introduces France with the Hundred Years' War, whatever happened in the save. Takes the script that chooses these texts,
// and returns it with a general text for the given countries, or as it was if it looks different than expected.
[[nodiscard]] std::string introduceCountries(const std::string& script, const std::set<std::string>& tags);
} // namespace helpers

#endif // START_SCREEN_H
