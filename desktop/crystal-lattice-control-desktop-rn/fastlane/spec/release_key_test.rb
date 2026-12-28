# frozen_string_literal: true

require "fastlane"
require "minitest/autorun"

Fastlane::Actions.load_default_actions

# The key both macOS applications notarize with, and the identity a Mac
# that holds the certificate signs with (the user's decision of
# 2026-12-28: a release on such a Mac needs the release's key only).
class MacReleaseKeyTest < Minitest::Test
  SHARED = {
    "CRYSTAL_APPLE_KEY_ID" => "KEYID",
    "CRYSTAL_APPLE_ISSUER_ID" => "ISSUER",
    "CRYSTAL_APPLE_KEY_PATH" => "/keys/AuthKey_KEYID.p8",
  }.freeze
  NAMES = %w[
    DESKTOP_APP_STORE_CONNECT_KEY_ID
    DESKTOP_APP_STORE_CONNECT_ISSUER_ID
    DESKTOP_APP_STORE_CONNECT_KEY_PATH
    CRYSTAL_APPLE_KEY_ID
    CRYSTAL_APPLE_ISSUER_ID
    CRYSTAL_APPLE_KEY_PATH
    DEVELOPER_ID_APPLICATION_IDENTITY
  ].freeze

  def self.fastfile
    @fastfile ||= Fastlane::FastFile.new(
      File.expand_path("../Fastfile", __dir__),
    )
  end

  def setup
    @previous_values = NAMES.to_h { |name| [name, ENV[name]] }
    NAMES.each { |name| ENV.delete(name) }
    @fastfile = self.class.fastfile
  end

  def teardown
    @previous_values.each { |name, value| ENV[name] = value }
  end

  def test_the_release_s_key_stands_in_for_the_application_s_own_names
    SHARED.each { |name, value| ENV[name] = value }
    @fastfile.send(:adopt_release_key)
    assert_equal("KEYID", ENV["DESKTOP_APP_STORE_CONNECT_KEY_ID"])
    assert_equal("ISSUER", ENV["DESKTOP_APP_STORE_CONNECT_ISSUER_ID"])
    assert_equal("/keys/AuthKey_KEYID.p8", ENV["DESKTOP_APP_STORE_CONNECT_KEY_PATH"])
  end

  def test_a_value_named_for_the_application_is_kept
    SHARED.each { |name, value| ENV[name] = value }
    ENV["DESKTOP_APP_STORE_CONNECT_KEY_ID"] = "OWN"
    @fastfile.send(:adopt_release_key)
    assert_equal("OWN", ENV["DESKTOP_APP_STORE_CONNECT_KEY_ID"])
    assert_equal("ISSUER", ENV["DESKTOP_APP_STORE_CONNECT_ISSUER_ID"])
  end

  def test_nothing_is_named_when_nothing_is_given
    @fastfile.send(:adopt_release_key)
    %w[
      DESKTOP_APP_STORE_CONNECT_KEY_ID
      DESKTOP_APP_STORE_CONNECT_ISSUER_ID
      DESKTOP_APP_STORE_CONNECT_KEY_PATH
    ].each { |name| assert_nil(ENV[name], name) }
  end

  def test_an_identity_named_for_the_application_is_taken_as_it_is
    ENV["DEVELOPER_ID_APPLICATION_IDENTITY"] = "Named Identity"
    assert_equal("Named Identity", @fastfile.send(:signing_identity))
  end
end
