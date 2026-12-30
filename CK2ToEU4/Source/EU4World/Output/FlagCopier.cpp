#include "FlagCopier.h"
#include "Log.h"
#include <fstream>
#include <iterator>
#include <vector>

std::string helpers::withoutPalette(const std::string& tga)
{
	constexpr size_t headerSize = 18;
	const auto byte = [&tga](const size_t place) {
		return static_cast<size_t>(static_cast<unsigned char>(tga[place]));
	};
	const auto word = [&byte](const size_t place) {
		return byte(place) + 256 * byte(place + 1);
	};
	if (tga.size() < headerSize)
		return tga;
	const auto pictureType = byte(2);
	const auto packed = pictureType == 9;
	if (byte(1) != 1 || (pictureType != 1 && !packed) || byte(16) != 8)
		return tga;

	const auto firstColour = word(3);
	const auto colours = word(5);
	const auto colourSize = byte(7) / 8;
	const auto pixels = word(12) * word(14);
	const auto palette = headerSize + byte(0);
	auto place = palette + colours * colourSize;
	if ((colourSize != 3 && colourSize != 4) || place > tga.size())
		return tga;

	std::string result = tga.substr(0, headerSize);
	result[0] = 0; // no comment
	result[1] = 0; // no palette
	result[2] = 2; // plain colours
	for (size_t i = 3; i < 8; ++i)
		result[i] = 0;
	result[16] = 32;
	result[17] = static_cast<char>((byte(17) & 0x30U) | 8U); // the same corner first, 8 bits of alpha
	result.reserve(headerSize + pixels * 4);

	const auto add = [&](const size_t index) {
		if (index < firstColour || index - firstColour >= colours)
			return false;
		const auto colour = palette + (index - firstColour) * colourSize;
		result.append(tga, colour, 3);
		result += '\xff'; // flags are opaque
		return true;
	};
	for (size_t done = 0; done < pixels;)
	{
		size_t count = 1;
		auto repeated = false;
		if (packed)
		{
			if (place >= tga.size())
				return tga;
			count = (byte(place) & 0x7fU) + 1;
			repeated = byte(place) & 0x80U;
			++place;
		}
		if (count > pixels - done || place + (repeated ? 1 : count) > tga.size())
			return tga;
		for (size_t i = 0; i < count; ++i)
			if (!add(byte(repeated ? place : place + i)))
				return tga;
		place += repeated ? 1 : count;
		done += count;
	}
	return result;
}

void helpers::copyFlag(const std::filesystem::path& from, const std::filesystem::path& to)
{
	std::ifstream input(from, std::ios::binary);
	const auto flag = withoutPalette(std::string(std::istreambuf_iterator<char>(input), {}));
	std::ofstream output(to, std::ios::binary);
	output << flag;
	if (flag.empty() || !output.good())
		Log(LogLevel::Warning) << "Could not copy the flag " << from.string();
}
