#include "AP_JSON.h"
#include <cstdio>
#include <memory>

static bool read_settings(const char *stage, bool expect_present)
{
    const std::unique_ptr<AP_JSON::value> root(AP_JSON::load_json("settings.json"));
    if (!root) {
        std::printf("%s: nullptr\n", stage);
        return !expect_present;
    }
    if (!root->is<AP_JSON::value::object>() || !root->contains("theme") ||
        !root->get("theme").is<std::string>()) {
        return false;
    }
    const std::string &theme = root->get("theme").get<std::string>();
    std::printf("%s: theme=%s\n", stage, theme.c_str());
    return expect_present && theme == "blue";
}

int main()
{
    if (!read_settings("present", true) ||
        std::rename("settings.json", "settings.held") != 0 ||
        !read_settings("missing", false) ||
        std::rename("settings.held", "settings.json") != 0 ||
        !read_settings("restored", true)) {
        return 1;
    }
    return 0;
}
