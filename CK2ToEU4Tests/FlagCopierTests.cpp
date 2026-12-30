#include "../CK2ToEU4/Source/EU4World/Output/FlagCopier.h"
#include "gtest/gtest.h"

using namespace std::string_literals;

namespace
{
// a picture of 3x1 with a palette of two colours: 1 2 3 and 4 5 6
std::string picture(const char type, const std::string& pixels)
{
	return "\0\x01"s + type + "\0\0\x02\0\x18\0\0\0\0\x03\0\x01\0\x08\x20"s + "\x01\x02\x03\x04\x05\x06"s + pixels;
}
const auto plain = "\0\0\x02\0\0\0\0\0\0\0\0\0\x03\0\x01\0\x20\x28"s + "\x04\x05\x06\xff\x04\x05\x06\xff\x01\x02\x03\xff"s;
} // namespace

TEST(CK2ToEU4_FlagCopierTests, palettesAreReplacedByColours)
{
	EXPECT_EQ(plain, helpers::withoutPalette(picture(1, "\x01\x01\0"s)));
}

TEST(CK2ToEU4_FlagCopierTests, packedPalettesAreReplacedByColours)
{
	EXPECT_EQ(plain, helpers::withoutPalette(picture(9, "\x81\x01\0\0"s))); // twice colour 1, then one pixel of colour 0
}

TEST(CK2ToEU4_FlagCopierTests, otherPicturesStayAsTheyAre)
{
	EXPECT_EQ(plain, helpers::withoutPalette(plain));
	EXPECT_EQ("", helpers::withoutPalette(""));
	for (const auto& broken: {picture(1, "\x01"s), picture(1, "\x01\x01\x07"s), picture(9, "\x81"s), picture(9, "\x85\x01"s)})
		EXPECT_EQ(broken, helpers::withoutPalette(broken));
}
