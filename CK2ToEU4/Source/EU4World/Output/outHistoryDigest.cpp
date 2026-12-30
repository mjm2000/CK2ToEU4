#include "../../CK2World/Dynasties/Dynasty.h"
#include "../../CK2World/Provinces/Province.h"
#include "../../CK2World/Titles/Title.h"
#include "../../Configuration/Configuration.h"
#include "../EU4World.h"
#include "HistoryScripts.h"
#include "Log.h"
#include <fstream>

namespace
{
// Writes "name": { "key": value, ... } for values that are JSON already.
void outputObject(std::ostream& output, const std::string& name, const std::map<std::string, std::string>& entries)
{
	output << ",\n" << helpers::asJson(name) << ": {";
	std::string separator = "\n";
	for (const auto& [key, value]: entries)
	{
		output << separator << '\t' << helpers::asJson(key) << ": " << value;
		separator = ",\n";
	}
	output << "\n}";
}
} // namespace

// scripts/history.py reads rulers and wars from the save itself. This tells it what became of the titles and counties in there.
void EU4::World::outputHistoryDigest(const Configuration& theConfiguration, const CK2::World& sourceWorld) const
{
	const auto path = "output" / theConfiguration.getOutputName() / "history_digest.json";
	std::ofstream output(path);
	if (!output.is_open())
	{
		Log(LogLevel::Warning) << "Could not create " << path.string() << ", nothing about the history will be added.";
		return;
	}
	const auto savePath = std::filesystem::absolute(theConfiguration.getSaveGamePath()).u8string();
	const auto startsLikeSave = theConfiguration.getStartDateOption() == Configuration::STARTDATE::CK;
	output << "{\n\"save\": " << helpers::asJson(std::string(savePath.begin(), savePath.end()));
	output << ",\n\"save_date\": \"" << sourceWorld.getConversionDate() << '"';
	output << ",\n\"start_date\": \"" << (startsLikeSave ? sourceWorld.getConversionDate().toString() : "1444.11.11") << '"';

	std::map<std::string, std::string> tags;
	std::map<std::string, std::vector<int>> counties;
	for (const auto& [tag, country]: countries)
		if (country->getTitle().second && !country->getProvinces().empty())
			tags.emplace(tag, helpers::asJson(country->getTitle().first));
	for (const auto& [provinceID, province]: provinces)
		if (province->getSourceProvince() && province->getSourceProvince()->getTitle().second)
			counties[province->getSourceProvince()->getTitle().first].push_back(provinceID);
	outputObject(output, "countries", tags);

	std::map<std::string, std::string> provinceLists;
	for (const auto& [county, provinceIDs]: counties)
	{
		std::string list;
		for (const auto provinceID: provinceIDs)
			list += (list.empty() ? "" : ", ") + std::to_string(provinceID);
		provinceLists.emplace(county, '[' + list + ']');
	}
	outputObject(output, "counties", provinceLists);

	std::map<std::string, std::string> names;
	for (const auto& [titleName, title]: sourceWorld.getTitles())
	{
		if (titleName.starts_with("b_"))
			continue;
		if (title && !title->getDisplayName().empty())
			names.emplace(titleName, helpers::asJson(title->getDisplayName()));
		else if (const auto& localization = localizationMapper.getLocBlockForKey(titleName); localization)
			names.emplace(titleName, helpers::asJson(localization->english));
	}
	outputObject(output, "titles", names);

	std::map<std::string, std::string> houses;
	for (const auto& [dynastyID, dynasty]: sourceWorld.getDynasties())
		if (dynasty && !dynasty->getName().empty())
			houses.emplace(std::to_string(dynastyID), helpers::asJson(dynasty->getName()));
	outputObject(output, "dynasties", houses);
	output << "\n}\n";
}
