#include "StartScreen.h"
#include <utility>

std::string helpers::introduceCountries(const std::string& script, const std::set<std::string>& tags)
{
	if (tags.empty())
		return script;
	std::string trigger = "\t\ttrigger = {\n\t\t\tOR = {\n";
	for (const auto& tag: tags)
		trigger += "\t\t\t\ttag = " + tag + "\n";
	trigger += "\t\t\t}\n\t\t}\n";

	auto result = script;
	for (const auto& [name, text]: {std::pair<std::string, std::string>{"StartScreenUpLeftTitle", "string_start_title_fallback"},
			  std::pair<std::string, std::string>{"StartScreenUpLeftDesc", "converter_start_screen_desc"}})
	{
		const std::string order = "random = no"; // the first text that fits is shown
		auto place = result.find("name = " + name);
		if (place != std::string::npos)
			place = result.find(order, place);
		if (place != std::string::npos)
			place = result.find('\n', place);
		if (place == std::string::npos)
			return script;
		result.insert(place + 1, "\ttext = {\n\t\tlocalisation_key = " + text + "\n" + trigger + "\t}\n");
	}
	return result;
}
