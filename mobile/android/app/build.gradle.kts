import java.util.Properties

plugins {
    id("com.android.application")
    // The Flutter Gradle Plugin must be applied after the Android and Kotlin Gradle plugins.
    id("dev.flutter.flutter-gradle-plugin")
}

// Release signing comes from android/key.properties (never committed) or the environment in CI.
val keyProperties = Properties().apply {
    val file = rootProject.file("key.properties")
    if (file.exists()) file.inputStream().use { load(it) }
}
fun signingValue(name: String, env: String): String? =
    keyProperties.getProperty(name) ?: System.getenv(env)

android {
    namespace = "ye.sehati.patient"
    compileSdk = flutter.compileSdkVersion
    ndkVersion = flutter.ndkVersion

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    defaultConfig {
        // Permanent once published (owner decision 2026-12-11).
        applicationId = "ye.sehati.patient"
        // Android 8.0 and newer (SPEC Phase 3).
        minSdk = 26
        targetSdk = flutter.targetSdkVersion
        versionCode = flutter.versionCode
        versionName = flutter.versionName
    }

    // One app, one package name, two store builds:
    // - google: Google Play (and any Android phone with Google services). Push via Firebase.
    // - huawei: Huawei AppGallery, for Huawei phones without Google services. Push via Huawei
    //   Push Kit, whose SDK is only in this flavor. Its AppGallery app id comes from
    //   key.properties ("hmsAppId") or the HUAWEI_APP_ID environment variable; without one the
    //   build still works with push off (SMS covers it).
    flavorDimensions += "store"
    productFlavors {
        create("google") {
            dimension = "store"
        }
        create("huawei") {
            dimension = "store"
            manifestPlaceholders["hmsAppId"] = signingValue("hmsAppId", "HUAWEI_APP_ID") ?: ""
            proguardFile("proguard-huawei.pro")
        }
    }

    signingConfigs {
        val storePath = signingValue("storeFile", "SEHATI_KEYSTORE")
        if (storePath != null) {
            create("release") {
                storeFile = file(storePath)
                storePassword = signingValue("storePassword", "SEHATI_KEYSTORE_PASSWORD")
                keyAlias = signingValue("keyAlias", "SEHATI_KEY_ALIAS")
                keyPassword = signingValue("keyPassword", "SEHATI_KEY_PASSWORD")
            }
        }
    }

    // Compress native libraries inside the APK: a much smaller download on slow networks,
    // at the cost of unpacking them once on install.
    packaging {
        jniLibs {
            useLegacyPackaging = true
        }
    }

    // Android lint crashes on the Firebase plugin's Kotlin sources (a lint bug, not ours);
    // our own code is checked by `flutter analyze` in CI.
    lint {
        checkReleaseBuilds = false
    }

    buildTypes {
        release {
            // Without a release key (local builds, CI checks) fall back to the debug key.
            signingConfig = signingConfigs.findByName("release") ?: signingConfigs.getByName("debug")
            isMinifyEnabled = true
            isShrinkResources = true
        }
    }
}

kotlin {
    compilerOptions {
        jvmTarget = org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17
    }
}

flutter {
    source = "../.."
}

dependencies {
    // AppCompat themes: the fingerprint prompt (local_auth) needs them on Android 8 and older.
    implementation("androidx.appcompat:appcompat:1.7.1")
    // Huawei Push Kit, AppGallery build only (the Google Play build carries no HMS code).
    "huaweiImplementation"("com.huawei.hms:push:6.13.0.300")
}
